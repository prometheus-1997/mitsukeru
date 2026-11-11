import {api,configureEngineRecovery} from './api.js';

// Hosting control is separate from scientific job timing. The local engine is already running.
export async function ensureHostedEngine({hostname=location.hostname,request=api,pause=ms=>new Promise(resolve=>setTimeout(resolve,ms)),onProgress=()=>{},signal,attempts=120}={}) {
    if (hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '::1') return;
    onProgress('Connecting Onco engine…');
    let state = await request('/api/engine/start', {}, signal);
    for (let i=0; i<attempts; i++) {
        if (signal?.aborted) throw new DOMException('Aborted','AbortError');
        if (state?.ready === true) {
            try { await request('/api/health', undefined, signal); return; }
            catch (error) { if (error.name === 'AbortError') throw error; }
        }
        if (i === attempts-1) break;
        await pause(2000);
        state = await request('/api/engine/status', undefined, signal);
        if (['stopped','archived','paused'].includes(state?.state)) state = await request('/api/engine/start', {}, signal);
    }
    throw new Error('The Onco engine is still connecting. Try again shortly.');
}

configureEngineRecovery(signal=>ensureHostedEngine({signal}));

