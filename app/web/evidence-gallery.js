const figures = [
    ['mapk1-scaffold-screening.png', 'New · MAPK1 scaffold holdout', '8 measured actives in the first 115, versus 6 for nearest-active similarity. Research assay model.'],
    ['egfr-erlotinib-transfer.png', 'New · EGFR scaffold transfer', 'Three ligand comparisons. RMSD improved in each; two follow-ups still require refinement.'],
    ['braf-docking-overlay.png', 'Docking pose overlay', 'See two predicted poses against the BRAF crystal ligand.'],
    ['matched-docking-baselines.png', 'Docking baselines', 'First-pose recovery across six known-pocket cases.'],
    ['unknown-pocket-docking.png', 'Unseen pocket test', 'Pose recovery when the binding pocket is withheld.'],
    ['v1-v2-capabilities.png', 'V1 to V2', 'Reported V1 gaps alongside verified V2 capabilities.'],
    ['onco-engine-actual.png', 'Onco neural architecture', '744,449 trained parameters, drawn from the saved weights.'],
    ['neural-training-history.png', 'Onco training history', 'Validation loss and the saved checkpoint across 44 epochs.'],
    ['binding-variant-benchmarks.png', 'Binding and PTEN predictions', 'Two separate internal holdouts with distinct endpoints.'],
    ['functional-hit-evidence.png', 'ESR1 functional screening', 'Four measured actives in the first 25 ranked compounds.'],
    ['cpu-scoring-benchmark.png', 'CPU scoring benchmark', 'Measured scoring time and rank agreement.'],
];

export function evidenceGallery() {
    return `<section class="mk2-benchmarks" aria-labelledby="benchmark-title">
        <div class="mk2-wrap">
          <div class="mk2-section-head"><h2 id="benchmark-title">Benchmarks</h2><p>Choose a measured result and open its full figure. Each caption identifies the test conditions.</p></div>
          <div class="benchmark-controls">
            <label class="benchmark-select-label">Choose a benchmark<select id="benchmark-select">${figures.map(([,title],index)=>`<option value="${index}">${title}</option>`).join('')}</select></label><output id="benchmark-position" aria-live="polite"></output>
            <div><button type="button" data-gallery-step="-1" aria-label="Previous figure">←</button>
            <button type="button" data-gallery-step="1" aria-label="Next figure">→</button></div>
          </div>
          <div class="benchmark-track" tabindex="0" role="region" aria-label="Swipeable benchmark figures">
          ${figures.map(([file, title, detail]) => `<figure>
             <a href="./assets/${file}" target="_blank" rel="noopener" aria-label="Open ${title} at full size"><img src="./assets/${file}" width="1600" height="900" loading="lazy" alt="${title}"></a>
             <figcaption><strong>${title}</strong><span>${detail}</span></figcaption>
          </figure>`).join('')}
          </div>
        </div>
    </section>`;
}

export function initEvidenceGallery() {
    const track = document.querySelector('.benchmark-track');
    if (!track) return;
    const slides = [...track.children];
    const output = document.querySelector('#benchmark-position');
    const select = document.getElementById('benchmark-select');
    const [previous, next] = document.querySelectorAll('[data-gallery-step]');
    let current = 0;
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const position = slide => slide.offsetLeft - slides[0].offsetLeft;
    function render() {
        output.textContent = `${current + 1} / ${slides.length} · ${figures[current][1]}`;
        select.value=String(current);
        previous.disabled = current === 0;
        next.disabled = current === slides.length - 1;
    }
    function go(index) {
        const target = Math.max(0, Math.min(index, slides.length - 1));
        track.scrollTo({left: position(slides[target]), behavior: motion.matches ? 'instant' : 'smooth'});
    }
    select.onchange=()=>go(Number(select.value));
    previous.onclick = () => go(current - 1);
    next.onclick = () => go(current + 1);
    track.addEventListener('scroll', () => {
        current = slides.reduce((best, slide, index) =>
            Math.abs(position(slide) - track.scrollLeft) < Math.abs(position(slides[best]) - track.scrollLeft) ? index : best, 0);
        render();
    }, {passive: true});
    track.addEventListener('keydown', event => {
        if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
        event.preventDefault();
        go(event.key === 'Home' ? 0 : event.key === 'End' ? slides.length - 1 : current + (event.key === 'ArrowRight' ? 1 : -1));
    });
    render();
}
