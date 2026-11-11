import {evidenceGallery} from './evidence-gallery.js';
import {families,familyName} from './architecture.js';
export const arrow='<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>';
export function home(){return `
<section class="mk2-hero" aria-labelledby="hero-title">
  <div class="mk2-film" aria-hidden="true"><video id="hero-video" muted loop playsinline preload="auto" poster="./assets/particles-poster.jpg"></video></div>
  <div class="mk2-hero-shade" aria-hidden="true"></div>
  <div class="mk2-wrap hero-stage">
    <div class="mk2-hero-copy">
      <h1 id="hero-title">Fourteen billion years.<br>A new connection for <em>life.</em></h1>
      <p>Choose a cancer target. Inspect its structure, design molecules and rank candidates.</p>
      <div class="hero-actions"><a class="button mk2-primary" href="#workbench">Open workbench ${arrow}</a><button type="button" class="hero-benchmarks text-button" data-action="benchmarks">See benchmarks</button></div>
    </div>
    <div class="hero-film-controls"><span>A MetaStability product</span><button class="motion-control text-button" aria-label="Pause film" aria-pressed="false">Pause film</button></div>
  </div>
</section>
<section class="mk2-story"><div class="mk2-wrap mk2-story-grid"><h2>Life is built<br>on connections.<br><span class="mk2-gradient-red mk2-underline">Cancer changes them.</span></h2><div><p class="mk2-poem">The particles that became us crossed time and space. Their smallest interactions now shape the lives we’re working to protect.</p><p>Mitsukeru connects a defined cancer target and state to inspectable structures, candidate comparisons and research decisions. Experimental evidence and computational estimates remain distinguishable.</p></div></div></section>
<section class="mk2-engines-preview ms-system"><div class="mk2-wrap"><div class="ms-system-head"><div><h2>Mitsukeru <span class="mk2-gradient-blue">Engine<sup>™</sup></span></h2><p class="ms-powered">Powered by <strong>MetaStability</strong></p></div><p>From cancer context to molecular design.<br>Four specialist cores, with DualProof carrying evidence across the workflow.</p></div><div class="ms-core-track">${families.slice(0,3).map((f,i)=>`<a class="ms-core tone-${f.color}" href="#science/engines/${f.id}"><div class="ms-core-title"><h3>${familyName(f)}</h3>${arrow}</div><span>${f.role}</span><p>${f.line}</p><div class="ms-core-method">${['Target state · Assay context · Evidence','Core constraints · Chemistry · Diversity','Terrain · Contacts · Structural checks'][i]}</div></a>`).join('')}</div><a class="ms-proof-band" href="#science/engines/learn"><div><h3>mS·Learn</h3><span>MetaStability Onco Engine</span></div><p>Assay-specific prediction. Reviewable study records.<br>DualProof keeps source evidence attached to every core.</p><span class="ms-proof-arrow" aria-hidden="true">${arrow}</span></a></div></section>
${evidenceGallery()}
<section class="mk2-close"><div class="mk2-wrap"><h2>The science is molecular.<br><strong>The reason is human.</strong></h2><a class="button" href="#contact">Start a conversation ${arrow}</a></div></section>`;}

