import {createPoseContactBatch} from './pose-contact-kernel.js';

function pack(xyz) {
    if (!Array.isArray(xyz) || !xyz.length || xyz.length % 3 || !xyz.every(Number.isFinite)) throw Error('Invalid coordinates');
    const packed = new Float64Array(xyz.length / 3 * 4);
    for (let i = 0; i < xyz.length / 3; i++) {
        for (let j = 0; j < 3; j++) {
            const v = xyz[i * 3 + j];
            if (!Number.isFinite(Math.fround(v))) throw Error('Coordinates exceed numeric range');
            packed[i * 4 + j] = v;
        }
    }
    return packed;
}
function ligandCoordinates(molfile) {
    if (typeof molfile !== 'string' || molfile.length > 1000000) throw Error('Invalid pose');
    const lines = molfile.split(/\r?\n/), count = Number(lines[3]?.slice(0, 3));
    if (!Number.isInteger(count) || count < 1 || count > 999 || !lines[3].includes('V2000') || lines.length < 4 + count) throw Error('Unsupported pose format');
    const xyz = [];
    for (const line of lines.slice(4, 4 + count)) {
        const element = line.slice(31, 34).trim();
        if (!/^[A-Z][a-z]?$/.test(element)) throw Error('Invalid pose atom');
        if (element === 'H' || element === 'D') continue;
        for (const start of [0, 10, 20]) {
            const value = line.slice(start, start + 10).trim();
            if (!value || !Number.isFinite(Number(value))) throw Error('Invalid pose coordinate');
            xyz.push(Number(value));
        }
    }
    return pack(xyz);
}
function cpuAtom(receptor, ligand, j) {
    let count = 0;
    for (let i = 0; i < receptor.length; i += 4) {
        const x = receptor[i] - ligand[j], y = receptor[i+1] - ligand[j+1], z = receptor[i+2] - ligand[j+2];
        if (x*x + y*y + z*z <= 16) count++;
    }
    return count;
}
function cpu(receptor, ligand) {
    return Uint32Array.from({length:ligand.length / 4}, (_, j) => cpuAtom(receptor, ligand, j*4));
}
let receptor, device, batch, initialized=false, backend=null;
let running=false, pending=null;
function releaseGPU() { batch?.close(); batch=null; device?.destroy(); device=null; }
async function compute(data) {
    const incoming=pack(data.receptor), ligand=ligandCoordinates(data.molfile);
    if (!receptor || incoming.length !== receptor.length || incoming.some((v,i)=>v!==receptor[i])) {
        releaseGPU(); receptor=incoming; initialized=false; backend=null;
    }
    if (!initialized) {
        initialized=true;
        try {
            const adapter=await navigator.gpu?.requestAdapter();
            if(adapter && !adapter.info?.isFallbackAdapter) {
                device=await adapter.requestDevice();
                batch=await createPoseContactBatch(device,Float32Array.from(receptor));
            }
        } catch (_) { releaseGPU(); }
    }
    const exactGPU=async()=>{
        const counts=await batch.score(Float32Array.from(ligand),16);
        for(let j=0;j<counts.length;j++) if(counts[j]&0x80000000) counts[j]=cpuAtom(receptor,ligand,j*4);
        return counts;
    };
    let counts;
    if(batch && backend!=='CPU worker') {
        try {
            const start=performance.now();
            counts=await exactGPU();
            const gpuMs=performance.now()-start;
            if(backend===null) {
                const startCPU=performance.now(), reference=cpu(receptor,ligand), cpuMs=performance.now()-startCPU;
                if(reference.some((v,i)=>v!==counts[i])) { releaseGPU(); backend='CPU worker'; }
                else backend=gpuMs < cpuMs ? 'WebGPU' : 'CPU worker';
                if(backend==='CPU worker') counts=reference;
            }
        } catch (_) { releaseGPU(); backend='CPU worker'; counts=null; }
    }
    if(!counts) { counts=cpu(receptor,ligand); backend='CPU worker'; }
    return {id:data.id,backend,pairs:counts.reduce((a,b)=>a+b,0),contactingAtoms:counts.filter(n=>n>0).length,ligandAtoms:counts.length};
}
self.onmessage=({data})=>{
    pending=data;
    if(running)return;
    running=true;
    (async()=>{
        while(pending) {
            const current=pending; pending=null;
            try { self.postMessage(await compute(current)); }
            catch(error) { self.postMessage({id:current.id,error:error.message}); }
        }
        running=false;
    })();
};
