let mediaPromise;
let dispose=()=>{};
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
let userPaused=reduced.matches;
function media(){return Promise.resolve('./assets/hero-loop.mp4');}
export function stopHero(){dispose();dispose=()=>{};}
export async function startHero(){
 const video=document.querySelector('#hero-video'),button=document.querySelector('.motion-control');if(!video||!button)return;
 let stopped=false,lastTime=0,lastProgress=performance.now(),recoveries=0,frameId=0,frames=0,loops=0;
 video.muted=true;video.defaultMuted=true;video.playsInline=true;video.loop=true;video.preload='auto';
 const state=(name)=>{video.dataset.mediaState=name;button.setAttribute('aria-pressed',String(userPaused));button.setAttribute('aria-label',userPaused?'Play background film':'Pause background film');button.textContent=userPaused?'Play film':'Pause film';};
 const play=async()=>{if(stopped||userPaused||document.hidden)return;try{await video.play();if(!stopped){state('playing');}}catch(e){if(stopped||e.name==='AbortError')return;state('blocked');button.textContent='Play film';button.setAttribute('aria-label','Play background film');}};
 const time=()=>{const t=video.currentTime;if(t<lastTime-.5){loops++;video.dataset.loops=String(loops);}if(Math.abs(t-lastTime)>.01){lastProgress=performance.now();recoveries=0;}lastTime=t;};
 const count=()=>{if(stopped)return;video.dataset.frames=String(++frames);if(video.requestVideoFrameCallback)frameId=video.requestVideoFrameCallback(count);};
 const toggle=()=>{if(video.dataset.mediaState==='blocked'||video.dataset.mediaState==='error')userPaused=false;else userPaused=!userPaused;if(userPaused){video.pause();state('paused');}else if(video.error){mediaPromise=null;media().then(url=>{if(!stopped){video.src=url;video.load();play();}}).catch(fail);}else play();};
 const fail=()=>{if(stopped)return;state('error');button.textContent='Retry film';button.setAttribute('aria-label','Retry background film');};
 const visibility=()=>{if(document.hidden)video.pause();else play();};
 const ended=()=>{if(!userPaused){video.currentTime=0;play();}};
 video.addEventListener('timeupdate',time);video.addEventListener('canplay',play);video.addEventListener('error',fail);video.addEventListener('ended',ended);button.addEventListener('click',toggle);document.addEventListener('visibilitychange',visibility);
 const timer=setInterval(()=>{if(stopped||userPaused||document.hidden||!video.src)return;const idle=performance.now()-lastProgress;if(video.paused||idle>2500)play();if(idle>6000&&recoveries<3){recoveries++;const position=video.currentTime;video.load();video.currentTime=Math.min(position,7.8);play();}},1000);
 dispose=()=>{stopped=true;clearInterval(timer);if(video.cancelVideoFrameCallback&&frameId)video.cancelVideoFrameCallback(frameId);video.removeEventListener('timeupdate',time);video.removeEventListener('canplay',play);video.removeEventListener('error',fail);video.removeEventListener('ended',ended);button.removeEventListener('click',toggle);document.removeEventListener('visibilitychange',visibility);video.pause();video.removeAttribute('src');video.load();};
 state(userPaused?'paused':'loading');
 try{const url=await media();if(stopped)return;video.src=url;video.load();if(video.requestVideoFrameCallback)frameId=video.requestVideoFrameCallback(count);play();}catch{fail();}
}
