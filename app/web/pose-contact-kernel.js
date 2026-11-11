/* WebGPU contact counts. High output bit flags a float32 cutoff boundary for CPU64 recheck. Coordinates: vec4<f32>. */
const pipelines = new WeakMap();
function pipelineFor(device) {
    if (!pipelines.has(device)) {
        const shader = device.createShaderModule({code: `
struct Params { cutoff2: f32 }
@group(0) @binding(0) var<storage,read> receptor: array<vec4<f32>>;
@group(0) @binding(1) var<storage,read> ligand: array<vec4<f32>>;
@group(0) @binding(2) var<uniform> params: Params;
@group(0) @binding(3) var<storage,read_write> contacts: array<u32>;
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
    if (id.x >= arrayLength(&ligand)) { return; }
    var count = 0u;
    var boundary = false;
    for (var i = 0u; i < arrayLength(&receptor); i++) {
        let delta = receptor[i].xyz - ligand[id.x].xyz;
        let d2 = dot(delta, delta);
        if (d2 <= params.cutoff2) { count++; }
        // Conservative float32 error band; exact original-coordinate check is
        // required for flagged ligand atoms, including large coordinate offsets.
        let a = max(abs(receptor[i].xyz), abs(ligand[id.x].xyz));
        let scale = max(a.x, max(a.y, a.z));
        let error = 0.000007629395 * (1.0 + scale) * (1.0 + sqrt(d2))
                    + 9.094947e-13 * scale * scale;
        if (abs(d2 - params.cutoff2) <= error) { boundary = true; }
    }
    contacts[id.x] = count | select(0u, 0x80000000u, boundary);
}
`});
        const pending = device.createComputePipelineAsync({
            layout: 'auto', compute: {module: shader, entryPoint: 'main'},
        }).catch(error => {
            pipelines.delete(device);
            throw error;
        });
        pipelines.set(device, pending);
    }
    return pipelines.get(device);
}

export async function createPoseContactBatch(device, receptor) {
    const max = Math.min(device.limits.maxStorageBufferBindingSize, device.limits.maxBufferSize);
    if (!(receptor instanceof Float32Array) || !receptor.length || receptor.length % 4 ||
        receptor.byteLength > max || !receptor.every(Number.isFinite)) {
        throw new RangeError('Expected finite packed receptor coordinates within device limits');
    }
    const pipeline = await pipelineFor(device);
    const input = GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST;
    const r = device.createBuffer({size: receptor.byteLength, usage: input});
    device.queue.writeBuffer(r, 0, receptor);
    let closed = false;
    return {
        close() { closed = true; r.destroy(); },
        async score(ligand, cutoffSquared) {
            const nl = ligand.length / 4;
            const groups = Math.ceil(nl / 64);
            if (closed) throw new Error('Contact batch closed');
            if (!(ligand instanceof Float32Array) || !Number.isInteger(nl) || !nl ||
                !ligand.every(Number.isFinite) || !Number.isFinite(Math.fround(cutoffSquared)) || cutoffSquared < 0 ||
                groups > device.limits.maxComputeWorkgroupsPerDimension || ligand.byteLength > max) {
                throw new RangeError('Expected finite packed ligand coordinates and cutoff within device limits');
            }
            const buffers = [];
            const create = (size, usage) => {
                const buffer = device.createBuffer({size, usage});
                buffers.push(buffer);
                return buffer;
            };
            try {
                const l = create(ligand.byteLength, input);
                const p = create(4, GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST);
                const out = create(nl * 4, GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC);
                const read = create(nl * 4, GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST);
                device.queue.writeBuffer(l, 0, ligand);
                device.queue.writeBuffer(p, 0, new Float32Array([cutoffSquared]));
                const bind = device.createBindGroup({
                    layout: pipeline.getBindGroupLayout(0),
                    entries: [r, l, p, out].map((buffer, binding) => ({binding, resource: {buffer}})),
                });
                const encoder = device.createCommandEncoder();
                const pass = encoder.beginComputePass();
                pass.setPipeline(pipeline);
                pass.setBindGroup(0, bind);
                pass.dispatchWorkgroups(groups);
                pass.end();
                encoder.copyBufferToBuffer(out, 0, read, 0, nl * 4);
                device.queue.submit([encoder.finish()]);
                await read.mapAsync(GPUMapMode.READ);
                return new Uint32Array(read.getMappedRange().slice(0));
            } finally {
                for (const buffer of buffers) buffer.destroy();
            }
        },
    };
}

export async function poseContactsGPU(device, receptor, ligand, cutoffSquared) {
    const batch = await createPoseContactBatch(device, receptor);
    try {
        return await batch.score(ligand, cutoffSquared);
    } finally {
        batch.close();
    }
}
