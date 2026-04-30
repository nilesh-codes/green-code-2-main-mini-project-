document.addEventListener('DOMContentLoaded', () => {
    // Initial syntax highlighting setup
    hljs.highlightAll();
});

async function convertCode() {
    const pythonCode = document.getElementById('python-code').value;
    const alertBox = document.getElementById('alert-box');
    const carbonDashboard = document.getElementById('carbon-dashboard');
    const btn = document.getElementById('convert-btn');

    if (!pythonCode.trim()) {
        showAlert('Please enter some Python code before analyzing.');
        return;
    }

    try {
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> <span class="btn-text">Analyzing...</span>';
        btn.disabled = true;

        const response = await fetch('/convert', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ code: pythonCode })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            showAlert(data.error || 'Syntax error or unsupported code provided.');
            carbonDashboard.classList.remove('show');
            setTimeout(() => carbonDashboard.classList.add('hidden'), 300);
            return;
        }

        // Hide existing alerts on success
        alertBox.classList.add('hidden');

        // Render converted C Code
        const cCodeEl = document.getElementById('c-code');
        cCodeEl.textContent = data.c_code;

        // Trigger Highlight.js on the C output
        delete cCodeEl.dataset.highlighted;
        hljs.highlightElement(cCodeEl);

        // Update stats dashboard with animated reveal
        updateDashboard(data.analysis);

    } catch (err) {
        showAlert('Network error or server down. Ensure the Flask server is running.');
    } finally {
        btn.innerHTML = '<i class="fa-solid fa-bolt"></i> <span class="btn-text">Convert & Analyze</span>';
        btn.disabled = false;
    }
}

// ---------------------------------------------------------------------------
// Format a scientific-notation string like "1.4641e-07" into "1.4641 × 10⁻⁷"
// ---------------------------------------------------------------------------
function fmtSci(sciStr) {
    if (!sciStr) return '—';
    const parts = sciStr.split('e');
    if (parts.length !== 2) return sciStr;
    const coeff = parseFloat(parts[0]).toFixed(4);
    const exp = parseInt(parts[1], 10);
    const superDigits = { '0':'⁰','1':'¹','2':'²','3':'³','4':'⁴','5':'⁵','6':'⁶','7':'⁷','8':'⁸','9':'⁹' };
    const sign = exp < 0 ? '⁻' : '';
    const digits = Math.abs(exp).toString().split('').map(d => superDigits[d]).join('');
    return `${coeff} × 10${sign}${digits}`;
}

function updateDashboard(analysis) {
    // ── Carbon Emission Calculation (GSF) ──
    const ce = analysis.carbon_emission;
    if (!ce) return;

    const orig = ce.original;
    const opt  = ce.optimized;

    // Stat cards
    document.getElementById('carbon-original').innerText  = fmtSci(orig.co2_grams_sci) + ' g';
    document.getElementById('carbon-optimized').innerText = fmtSci(opt.co2_grams_sci) + ' g';
    document.getElementById('carbon-reduction').innerText = `${ce.reduction_percent}%`;

    // Step-by-step breakdown — Original
    document.getElementById('orig-joules').innerText = orig.energy_joules.toFixed(4) + ' J';
    document.getElementById('orig-kwh').innerText    = fmtSci(orig.energy_kwh_sci) + ' kWh';
    document.getElementById('orig-co2').innerText    = fmtSci(orig.co2_grams_sci) + ' gCO₂e';

    // Step-by-step breakdown — Optimized
    document.getElementById('opt-joules').innerText = opt.energy_joules.toFixed(4) + ' J';
    document.getElementById('opt-kwh').innerText    = fmtSci(opt.energy_kwh_sci) + ' kWh';
    document.getElementById('opt-co2').innerText    = fmtSci(opt.co2_grams_sci) + ' gCO₂e';

    // Reveal with animation
    const carbonDashboard = document.getElementById('carbon-dashboard');
    carbonDashboard.classList.remove('hidden');
    void carbonDashboard.offsetWidth;
    carbonDashboard.classList.add('show');
}

function showAlert(msg) {
    const alertBox = document.getElementById('alert-box');
    const alertMsg = document.getElementById('alert-message');
    alertMsg.innerText = msg;
    alertBox.classList.remove('hidden');
}

