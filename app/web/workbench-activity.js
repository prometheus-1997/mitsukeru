const ACTIVE = new Set(['queued', 'preparing', 'running', 'validating', 'cancelling']);

export function workbenchActivity(signal) {
    const panel = document.getElementById('workbench-activity');
    const active = new Map();
    function duration(seconds) {
        const value = Math.max(0, Math.floor(seconds));
        return Math.floor(value / 60) + 'm ' + String(value % 60).padStart(2, '0') + 's';
    }
    function render() {
        panel.hidden = !active.size;
        const now = Date.now() / 1000;
        for (const row of active.values()) {
            row.time.textContent = duration(now - row.started) + ' elapsed';
        }
    }
    function set(key, title, detail, job) {
        if (signal.aborted) return;
        if (!detail || (job && !ACTIVE.has(job.status))) {
            active.get(key)?.line.remove();
            active.delete(key);
            render();
            return;
        }
        let row = active.get(key);
        if (!row) {
            const line = document.createElement('div');
            line.className = 'activity-line';
            const status = document.createElement('strong');
            status.setAttribute('role', 'status');
            const time = document.createElement('span');
            time.className = 'activity-time';
            line.append(status, time);
            panel.append(line);
            row = {line, status, time, started: Date.now() / 1000};
            active.set(key, row);
        }
        if (Number.isFinite(job?.submitted) && job.submitted > 0) row.started = job.submitted;
        const label = title + ' · ' + detail;
        if (row.status.textContent !== label) row.status.textContent = label;
        render();
    }
    const timer = setInterval(render, 1000);
    signal.addEventListener('abort', () => clearInterval(timer), {once:true});
    return set;
}
