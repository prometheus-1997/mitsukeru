import Lenis from './assets/lenis.js';
let lenis;
export function stopPublicMotion(){lenis?.destroy();lenis=null;}
export function publicScroll(target){const el=typeof target==='string'?document.querySelector(target):target;if(!el)return;const top=Math.max(0,el.getBoundingClientRect().top+scrollY-100);if(lenis)lenis.scrollTo(top,{duration:.8});else window.scrollTo({top,behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'});}
export function startPublicMotion(){if(!matchMedia('(prefers-reduced-motion:reduce)').matches)lenis=new Lenis({autoRaf:true,lerp:.09,smoothWheel:true});}
