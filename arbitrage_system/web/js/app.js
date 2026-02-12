/* ============================================================
   ArbitrageHunter — Frontend Application
   ============================================================ */
const API = '/api';
let currentView = 'dashboard';
let candidateFilter = 'all';
let candidatePage = 1;
const PER_PAGE = 20;
let revenueChart = null;
let categoryChart = null;

// ---- Boot ----
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initAnalyzer();
    initScanner();
    initCandidates();
    initSettings();
    initTopbar();
    checkHealth();
    setInterval(checkHealth, 30000);
    loadDashboard();
    loadHowItWorks();
});

// ================================================================
//  NAVIGATION
// ================================================================
function initNavigation() {
    document.querySelectorAll('[data-view]').forEach(el => {
        el.addEventListener('click', e => {
            e.preventDefault();
            switchView(el.dataset.view);
        });
    });
    // Mobile
    const toggle = document.getElementById('menuToggle');
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    if (toggle) toggle.addEventListener('click', () => { sidebar.classList.toggle('open'); overlay.classList.toggle('open'); });
    if (overlay) overlay.addEventListener('click', () => { sidebar.classList.remove('open'); overlay.classList.remove('open'); });
}

const VIEW_META = {
    dashboard: ['Dashboard', 'Overview of your arbitrage operations'],
    analyzer: ['Product Analyzer', 'Deep-dive analysis on any product'],
    scanner: ['Category Scanner', 'Bulk scan eBay categories for opportunities'],
    candidates: ['Candidates', 'Review and manage discovered products'],
    history: ['Run History', 'All past scans and their results'],
    'how-it-works': ['How It Works', 'Learn how the analysis pipeline operates'],
    settings: ['Settings', 'Configure thresholds, API keys, and preferences'],
};

function switchView(view) {
    currentView = view;
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const el = document.getElementById(`view-${view}`);
    if (el) el.classList.add('active');
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.querySelector(`.nav-item[data-view="${view}"]`)?.classList.add('active');
    const meta = VIEW_META[view] || [view, ''];
    document.getElementById('pageTitle').textContent = meta[0];
    document.getElementById('pageSubtitle').textContent = meta[1];
    // Refresh data for the selected view
    if (view === 'dashboard') loadDashboard();
    if (view === 'candidates') loadCandidates();
    if (view === 'history') loadHistory();
    // Close mobile sidebar
    document.getElementById('sidebar')?.classList.remove('open');
    document.getElementById('sidebarOverlay')?.classList.remove('open');
}

// ================================================================
//  TOPBAR
// ================================================================
function initTopbar() {
    document.getElementById('refreshBtn').addEventListener('click', () => {
        const btn = document.getElementById('refreshBtn');
        btn.classList.add('spinning');
        setTimeout(() => btn.classList.remove('spinning'), 800);
        if (currentView === 'dashboard') loadDashboard();
        else if (currentView === 'candidates') loadCandidates();
        else if (currentView === 'history') loadHistory();
        else toast('Refreshed', 'info');
    });
}

// ================================================================
//  HEALTH
// ================================================================
async function checkHealth() {
    try {
        const r = await fetch('/health');
        const d = await r.json();
        const hEl = document.getElementById('systemHealth');
        if (d.status === 'ok') {
            hEl.innerHTML = '<span class="health-dot online"></span><span>System Online</span>';
        } else {
            hEl.innerHTML = '<span class="health-dot offline"></span><span>Degraded</span>';
        }
    } catch {
        document.getElementById('systemHealth').innerHTML = '<span class="health-dot offline"></span><span>Offline</span>';
    }
}

// ================================================================
//  DASHBOARD
// ================================================================
async function loadDashboard() {
    try {
        const [summary, charts, cands] = await Promise.all([
            fetch(`${API}/analytics/summary`).then(r => r.json()),
            fetch(`${API}/analytics/charts`).then(r => r.json()),
            fetch(`${API}/candidates?per_page=5`).then(r => r.json()),
        ]);
        // KPIs
        document.getElementById('kpiTotal').textContent = summary.total_candidates ?? 0;
        document.getElementById('kpiApproved').textContent = summary.approved ?? 0;
        const pot = summary.total_profit ?? summary.total_profit_potential ?? 0;
        document.getElementById('kpiProfit').textContent = '$' + pot.toFixed(0);
        document.getElementById('kpiROI').textContent = (summary.avg_roi ?? 0).toFixed(0) + '%';
        // Nav badge
        const cc = document.getElementById('navCandidateCount');
        if (cc) cc.textContent = summary.total_candidates || '';
        // Charts
        renderRevenueChart(charts.daily_labels || [], charts.daily_candidates || []);
        renderCategoryChart(charts.category_labels || [], charts.category_counts || []);
        // Recent candidates table
        renderDashboardCandidates(cands.candidates || []);
    } catch (e) {
        console.error('Dashboard load failed', e);
    }
}

function renderRevenueChart(labels, values) {
    const ctx = document.getElementById('revenueChart');
    if (revenueChart) revenueChart.destroy();
    revenueChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels,
            datasets: [{
                label: 'Candidates Found',
                data: values,
                backgroundColor: 'rgba(99,102,241,.5)',
                borderColor: 'rgba(99,102,241,1)',
                borderWidth: 1,
                borderRadius: 4,
            }]
        },
        options: chartOptions('Candidates per Day'),
    });
}

function renderCategoryChart(labels, values) {
    const ctx = document.getElementById('categoryChart');
    if (categoryChart) categoryChart.destroy();
    const colors = ['#6366f1','#22c55e','#f59e0b','#ef4444','#a855f7','#3b82f6'];
    categoryChart = new Chart(ctx, {
        type: 'doughnut',
        data: { labels, datasets: [{ data: values, backgroundColor: colors.slice(0, values.length), borderWidth: 0 }] },
        options: {
            responsive: true, maintainAspectRatio: false,
            cutout: '65%',
            plugins: {
                legend: { position: 'bottom', labels: { color: '#a0a4c0', padding: 12, font: { size: 11 } } }
            }
        }
    });
}

function chartOptions(title) {
    return {
        responsive: true, maintainAspectRatio: false,
        plugins: {
            legend: { display: false },
            title: { display: false }
        },
        scales: {
            x: { grid: { color: 'rgba(42,45,66,.5)' }, ticks: { color: '#6c6f8e', font: { size: 11 } } },
            y: { grid: { color: 'rgba(42,45,66,.5)' }, ticks: { color: '#6c6f8e', font: { size: 11 } }, beginAtZero: true },
        }
    };
}

function renderDashboardCandidates(cands) {
    const tbody = document.getElementById('dashboardCandidatesBody');
    if (!cands.length) {
        tbody.innerHTML = '<tr><td colspan="8"><div class="empty-state"><i class="fas fa-inbox"></i><p>Run a scan to discover opportunities</p></div></td></tr>';
        return;
    }
    tbody.innerHTML = cands.map(c => candidateRow(c, true)).join('');
}

// ================================================================
//  ANALYZER
// ================================================================
function initAnalyzer() {
    document.getElementById('analyzeBtn').addEventListener('click', runAnalysis);
    document.getElementById('analyzerInput').addEventListener('keydown', e => { if (e.key === 'Enter') runAnalysis(); });
}

async function runAnalysis() {
    const query = document.getElementById('analyzerInput').value.trim();
    if (!query) { toast('Enter a product name', 'error'); return; }
    const mp = document.getElementById('analyzerMarketplace').value;
    // Show loading
    document.getElementById('analyzerResults').style.display = 'none';
    document.getElementById('analyzerError').style.display = 'none';
    document.getElementById('analyzerLoading').style.display = 'block';
    document.getElementById('analyzeBtn').disabled = true;
    animateSteps();
    try {
        const res = await fetch(`${API}/analyze-product`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ product_name: query, marketplace: mp }),
        });
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        document.getElementById('analyzerLoading').style.display = 'none';
        renderAnalysis(data);
    } catch (err) {
        document.getElementById('analyzerLoading').style.display = 'none';
        document.getElementById('analyzerError').style.display = 'block';
        document.getElementById('analyzerErrorMsg').textContent = err.message || 'Unknown error';
    } finally {
        document.getElementById('analyzeBtn').disabled = false;
    }
}

function animateSteps() {
    const steps = ['ls1','ls2','ls3','ls4'];
    let i = 0;
    const iv = setInterval(() => {
        if (i > 0) { const prev = document.getElementById(steps[i-1]); prev.classList.remove('active'); prev.classList.add('done'); }
        if (i < steps.length) { document.getElementById(steps[i]).classList.add('active'); }
        i++;
        if (i > steps.length) clearInterval(iv);
    }, 2500);
}

function renderAnalysis(d) {
    document.getElementById('analyzerResults').style.display = 'block';
    // Verdict
    const composite = d.composite_score ?? 0;
    const rec = (d.recommendation || '').toLowerCase();
    const badge = document.getElementById('verdictBadge');
    badge.textContent = d.recommendation || '--';
    badge.className = 'verdict-badge ' + (rec.includes('buy') ? 'buy' : rec.includes('avoid') ? 'avoid' : 'caution');
    document.getElementById('verdictProduct').textContent = d.product_name || d.query || '--';
    document.getElementById('verdictReason').textContent = d.reasoning || d.reason || '';
    // Score arc
    const pct = composite / 100;
    document.getElementById('scoreArc').style.strokeDashoffset = 283 - (283 * pct);
    document.getElementById('compositeScore').textContent = composite;
    // Marketplace comparison
    const eb = d.ebay || {};
    const am = d.amazon || {};
    const hasMP = eb.average_sold_price || eb.price || am.price;
    document.getElementById('mpComparison').style.display = hasMP ? 'block' : 'none';
    if (hasMP) {
        const ebPrice = eb.average_sold_price || eb.price || 0;
        document.getElementById('mpEbayPrice').textContent = '$' + Number(ebPrice).toFixed(2);
        document.getElementById('mpEbaySold').textContent = (eb.sold_count || 0).toLocaleString();
        document.getElementById('mpEbayActive').textContent = (eb.active_sellers || 0).toLocaleString();
        document.getElementById('mpEbayStr').textContent = (eb.str_percent || 0).toFixed(1) + '%';
        document.getElementById('mpEbaySuccess').textContent = (eb.success_percent || 0).toFixed(0) + '%';
        document.getElementById('mpEbayLink').href = eb.url || '#';
        document.getElementById('mpEbayLink').style.display = eb.url ? 'inline-flex' : 'none';
        document.getElementById('mpAmazonPrice').textContent = '$' + (am.price || 0).toFixed(2);
        document.getElementById('mpAmazonRating').textContent = (am.rating || 0).toFixed(1) + ' ★';
        document.getElementById('mpAmazonReviews').textContent = (am.review_count || 0).toLocaleString();
        document.getElementById('mpAmazonAsin').textContent = am.asin || '--';
        document.getElementById('mpAmazonLink').href = am.url || '#';
        document.getElementById('mpAmazonLink').style.display = am.url ? 'inline-flex' : 'none';
        // Margin pill
        const margin = ebPrice && am.price ? ((ebPrice - am.price) / am.price * 100) : 0;
        document.getElementById('marginPill').textContent = margin > 0 ? '+' + margin.toFixed(0) + '% Margin' : margin.toFixed(0) + '%';
        document.getElementById('marginPill').style.background = margin > 20 ? 'var(--green-bg)' : margin > 0 ? 'var(--orange-bg)' : 'var(--red-bg)';
        document.getElementById('marginPill').style.color = margin > 20 ? 'var(--green)' : margin > 0 ? 'var(--orange)' : 'var(--red)';
    }
    // Score bars
    setBar('demand', d.demand_score);
    setBar('profit', d.profit_potential);
    setBar('social', d.social_trend_score ?? d.social_score ?? 0);
    setBar('quality', d.quality_score ?? 0);
    // Competition
    const comp = d.competition || {};
    setBadge('compBadge', comp.verdict);
    document.getElementById('compSat').textContent = (comp.saturation_score || 0).toFixed(0);
    document.getElementById('compSellers').textContent = (comp.total_sellers || 0).toLocaleString();
    document.getElementById('compReason').textContent = comp.reason || '--';
    // Liquidity
    const liq = d.liquidity || {};
    setBadge('liqBadge', liq.score >= 70 ? 'High' : liq.score >= 40 ? 'Medium' : 'Low');
    document.getElementById('liqScore').textContent = liq.score ?? '--';
    document.getElementById('liqDays').textContent = liq.days_to_sell ?? liq.estimated_days_to_sell ?? '--';
    document.getElementById('liqTurn').textContent = liq.turnover_rate ?? '--';
    // Sustainability
    const sus = d.sustainability || {};
    setBadge('sustBadge', sus.verdict);
    document.getElementById('sustScore').textContent = sus.score ?? '--';
    document.getElementById('sustVerdict').textContent = sus.verdict || '--';
    const warnings = (sus.warnings || []).join(', ');
    document.getElementById('sustWarn').textContent = warnings || 'None';
    // Signals
    const sigGem = document.getElementById('sigGem');
    const sigCash = document.getElementById('sigCash');
    const sigNone = document.getElementById('sigNone');
    const isGem = d.is_hidden_gem || (d.signals && d.signals.hidden_gem);
    const isCash = d.is_fast_cash || (d.signals && d.signals.fast_cash);
    sigGem.style.display = isGem ? 'flex' : 'none';
    if (isCash) {
        sigCash.style.display = 'flex';
        document.getElementById('sigCashAmt').textContent = '$' + (d.weekly_profit_potential || 0).toFixed(0) + '/wk';
    } else { sigCash.style.display = 'none'; }
    sigNone.style.display = (!isGem && !isCash) ? 'flex' : 'none';
}

function setBar(name, val) {
    val = val || 0;
    document.getElementById(name + 'Bar').style.width = val + '%';
    document.getElementById(name + 'Val').textContent = val;
}

function setBadge(id, level) {
    const el = document.getElementById(id);
    el.textContent = level || '--';
    const l = (level || '').toLowerCase();
    if (l === 'low' || l === 'high' || l === 'good' || l === 'strong') {
        el.style.background = 'var(--green-bg)'; el.style.color = 'var(--green)';
    } else if (l === 'medium' || l === 'moderate') {
        el.style.background = 'var(--orange-bg)'; el.style.color = 'var(--orange)';
    } else {
        el.style.background = 'var(--red-bg)'; el.style.color = 'var(--red)';
    }
}

// ================================================================
//  SCANNER
// ================================================================
function initScanner() {
    document.getElementById('scanBtn').addEventListener('click', runScan);
    document.getElementById('scannerInput').addEventListener('keydown', e => { if (e.key === 'Enter') runScan(); });
    document.getElementById('exportCsvBtn').addEventListener('click', exportCSV);
}

async function runScan() {
    const query = document.getElementById('scannerInput').value.trim();
    if (!query) { toast('Enter a category', 'error'); return; }
    const mp = document.getElementById('scannerMarketplace').value;
    document.getElementById('scanResults').style.display = 'none';
    document.getElementById('scanPipeline').style.display = 'flex';
    document.getElementById('scanBtn').disabled = true;
    resetPipeline();
    try {
        // Simulate pipeline steps
        activatePipe(1);
        const res = await fetch(`${API}/scan`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ category: query, marketplace: mp }),
        });
        donePipe(1); activatePipe(2);
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        donePipe(2); activatePipe(3);
        await new Promise(r => setTimeout(r, 400));
        donePipe(3);
        renderScanResults(data.candidates || []);
        toast(`Found ${(data.candidates || []).length} candidates`, 'success');
        // Refresh nav count
        loadDashboard();
    } catch (err) {
        toast('Scan failed: ' + (err.message || 'Unknown'), 'error');
    } finally {
        document.getElementById('scanBtn').disabled = false;
    }
}

function resetPipeline() {
    [1,2,3].forEach(i => {
        const s = document.getElementById('pipe' + i);
        s.classList.remove('active','done');
        s.querySelector('.pipe-status').innerHTML = 'Pending';
    });
    document.querySelectorAll('.pipe-conn').forEach(c => c.classList.remove('done'));
}
function activatePipe(n) {
    const s = document.getElementById('pipe' + n);
    s.classList.add('active');
    s.querySelector('.pipe-status').innerHTML = '<div class="mini-spinner"></div>';
}
function donePipe(n) {
    const s = document.getElementById('pipe' + n);
    s.classList.remove('active');
    s.classList.add('done');
    s.querySelector('.pipe-status').innerHTML = '<i class="fas fa-check" style="color:var(--green)"></i>';
    // Mark connector
    const conns = document.querySelectorAll('.pipe-conn');
    if (n <= conns.length) conns[n-1]?.classList.add('done');
}

function renderScanResults(candidates) {
    document.getElementById('scanResults').style.display = 'block';
    document.getElementById('scanCount').textContent = candidates.length + ' found';
    const tbody = document.getElementById('scanResultsBody');
    if (!candidates.length) {
        tbody.innerHTML = '<tr><td colspan="9"><div class="empty-state"><i class="fas fa-search"></i><p>No products matched criteria</p></div></td></tr>';
        return;
    }
    tbody.innerHTML = candidates.map(c => candidateRow(c, false, true)).join('');
    attachActionHandlers(tbody);
}

// ================================================================
//  CANDIDATES
// ================================================================
function initCandidates() {
    document.querySelectorAll('.filter-pills .pill').forEach(pill => {
        pill.addEventListener('click', () => {
            document.querySelectorAll('.filter-pills .pill').forEach(p => p.classList.remove('active'));
            pill.classList.add('active');
            candidateFilter = pill.dataset.filter;
            candidatePage = 1;
            loadCandidates();
        });
    });
}

async function loadCandidates() {
    try {
        let url = `${API}/candidates?page=${candidatePage}&per_page=${PER_PAGE}`;
        if (candidateFilter === 'Approved') url += '&decision=Approved';
        else if (candidateFilter === 'Rejected') url += '&decision=Rejected';
        else if (candidateFilter === 'pending') url += '&decision=pending';
        const res = await fetch(url);
        const data = await res.json();
        const cands = data.candidates || [];
        const total = data.total || 0;
        const tbody = document.getElementById('candidatesBody');
        if (!cands.length) {
            tbody.innerHTML = '<tr><td colspan="10"><div class="empty-state"><i class="fas fa-inbox"></i><p>No candidates found</p></div></td></tr>';
        } else {
            tbody.innerHTML = cands.map(c => candidateRow(c, false, false, true)).join('');
            attachActionHandlers(tbody);
        }
        // Pagination
        const totalPages = Math.ceil(total / PER_PAGE) || 1;
        document.getElementById('candidateInfo').textContent = `Showing ${cands.length} of ${total}`;
        renderPagination(totalPages);
        // Nav count
        const cc = document.getElementById('navCandidateCount');
        if (cc) cc.textContent = total || '';
    } catch (e) {
        console.error('Load candidates failed', e);
    }
}

function renderPagination(totalPages) {
    const container = document.getElementById('candidatePagination');
    container.innerHTML = '';
    for (let i = 1; i <= Math.min(totalPages, 10); i++) {
        const btn = document.createElement('button');
        btn.textContent = i;
        if (i === candidatePage) btn.classList.add('active');
        btn.addEventListener('click', () => { candidatePage = i; loadCandidates(); });
        container.appendChild(btn);
    }
}

// ================================================================
//  SHARED: Candidate Row Builder
// ================================================================
function candidateRow(c, compact = false, withActions = false, withDecision = false) {
    const name = c.ebay_title || c.title || c.product_name || '--';
    const img = c.amazon_image_url || c.image_url || c.image || '';
    const ebPrice = c.ebay_price ?? c.buy_price ?? 0;
    const amPrice = c.amazon_price ?? c.sell_price ?? 0;
    const margin = c.roi_percent ?? c.margin_pct ?? (amPrice && ebPrice ? ((amPrice - ebPrice) / ebPrice * 100) : 0);
    const roi = c.roi_percent ?? c.roi ?? margin;
    const str = c.ebay_str_percent ?? c.sell_through_rate ?? c.str ?? 0;
    const risk = c.is_risky ? 'high' : (str > 20 ? 'low' : 'medium');
    const id = c.id || '';
    const ebayUrl = c.ebay_url || '';
    const amazonUrl = c.amazon_url || '';
    const decision = c.human_decision || '';

    const imgTag = img ? `<img src="${img}" class="product-thumb" onerror="this.style.display='none'">` : `<div class="product-thumb" style="display:grid;place-items:center;color:var(--text-3)"><i class="fas fa-box"></i></div>`;

    const linkCell = `<td><div class="link-cell">${ebayUrl ? `<a href="${ebayUrl}" target="_blank" class="ext-link ebay" title="eBay"><i class="fas fa-store"></i></a>` : ''}${amazonUrl ? `<a href="${amazonUrl}" target="_blank" class="ext-link amazon" title="Amazon"><i class="fab fa-amazon"></i></a>` : ''}</div></td>`;

    // Decision column for candidates view
    let decisionCell = '';
    if (withDecision) {
        const badge = decision === 'Approved' ? '<span class="status-badge status-approved">Approved</span>'
            : decision === 'Rejected' ? '<span class="status-badge status-rejected">Rejected</span>'
            : '<span class="status-badge status-pending">Pending</span>';
        decisionCell = `<td>${badge}</td>`;
    }

    // Status column for dashboard
    let statusCell = '';
    if (compact) {
        const badge = decision === 'Approved' ? '<span class="status-badge status-approved">✓</span>'
            : decision === 'Rejected' ? '<span class="status-badge status-rejected">✗</span>'
            : '<span class="status-badge status-pending">New</span>';
        statusCell = `<td>${badge}</td>`;
    }

    // Actions
    let actionsCell = '';
    if (withActions || withDecision) {
        actionsCell = `<td><div class="action-cell">`
            + `<button class="btn-approve" data-id="${id}" data-action="Approved" title="Approve"><i class="fas fa-check"></i></button>`
            + `<button class="btn-reject" data-id="${id}" data-action="Rejected" title="Reject"><i class="fas fa-times"></i></button>`
            + `</div></td>`;
    }

    if (compact) {
        return `<tr>
            <td><div class="product-cell">${imgTag}<strong>${truncate(name, 40)}</strong></div></td>
            <td>$${ebPrice.toFixed(2)}</td><td>$${amPrice.toFixed(2)}</td>
            <td class="${margin > 20 ? 'text-green' : margin > 0 ? 'text-orange' : 'text-red'}">${margin.toFixed(0)}%</td>
            <td>${roi.toFixed(0)}%</td><td>${str.toFixed(1)}%</td>
            <td><span class="risk-${risk}">${capitalize(risk)}</span></td>
            ${statusCell}
        </tr>`;
    }

    return `<tr>
        <td><div class="product-cell">${imgTag}<strong>${truncate(name, 50)}</strong></div></td>
        <td>$${ebPrice.toFixed(2)}</td><td>$${amPrice.toFixed(2)}</td>
        <td class="${margin > 20 ? 'text-green' : margin > 0 ? 'text-orange' : 'text-red'}">${margin.toFixed(0)}%</td>
        <td>${roi.toFixed(0)}%</td><td>${str.toFixed(1)}%</td>
        <td><span class="risk-${risk}">${capitalize(risk)}</span></td>
        ${linkCell}
        ${decisionCell}
        ${actionsCell}
    </tr>`;
}

function attachActionHandlers(container) {
    container.querySelectorAll('[data-action]').forEach(btn => {
        btn.addEventListener('click', async () => {
            const id = btn.dataset.id;
            const action = btn.dataset.action;
            if (!id) return;
            try {
                const res = await fetch(`${API}/candidates/${id}/decision`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ decision: action }),
                });
                if (!res.ok) throw new Error('Failed');
                toast(`Candidate ${action.toLowerCase()}`, 'success');
                if (currentView === 'candidates') loadCandidates();
                else if (currentView === 'scanner') { /* row updated visually */ }
                // Update row immediately
                const row = btn.closest('tr');
                if (row) {
                    const decTd = row.querySelector('.status-badge');
                    if (decTd) {
                        decTd.className = 'status-badge ' + (action === 'Approved' ? 'status-approved' : 'status-rejected');
                        decTd.textContent = action;
                    }
                }
            } catch (e) {
                toast('Action failed', 'error');
            }
        });
    });
}

// ================================================================
//  HISTORY
// ================================================================
async function loadHistory() {
    try {
        const res = await fetch(`${API}/runs`);
        const data = await res.json();
        const runs = data.runs || [];
        const tbody = document.getElementById('historyBody');
        if (!runs.length) {
            tbody.innerHTML = '<tr><td colspan="8"><div class="empty-state"><i class="fas fa-clock-rotate-left"></i><p>No scans yet</p></div></td></tr>';
            return;
        }
        tbody.innerHTML = runs.map(r => {
            const statusCls = r.status === 'done' ? 'status-done' : r.status === 'failed' ? 'status-failed' : 'status-running';
            return `<tr>
                <td>${r.run_id || r.id}</td>
                <td>${r.category || '--'}</td>
                <td>${r.marketplace || '--'}</td>
                <td>${r.candidates_found ?? r.found ?? '--'}</td>
                <td class="text-green">${r.approved_count ?? r.approved ?? 0}</td>
                <td class="text-red">${r.rejected_count ?? r.rejected ?? 0}</td>
                <td><span class="status-badge ${statusCls}">${capitalize(r.status)}</span></td>
                <td>${formatDate(r.created_at)}</td>
            </tr>`;
        }).join('');
    } catch (e) {
        console.error('History load failed', e);
    }
}

// ================================================================
//  HOW IT WORKS
// ================================================================
async function loadHowItWorks() {
    try {
        const res = await fetch(`${API}/how-it-works`);
        const data = await res.json();
        const container = document.getElementById('pipelineExplain');
        const steps = data.pipeline || data.steps || [];
        container.innerHTML = steps.map((s, i) => `
            <div class="how-step">
                <div class="how-step-num">${s.step || i + 1}</div>
                <div>
                    <h4>${s.name || s.title || ''}</h4>
                    <p>${s.description || ''}</p>
                    ${s.data_points ? '<div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:6px">' + s.data_points.map(dp => `<span style="font-size:11px;padding:2px 8px;border-radius:10px;background:var(--primary-bg);color:var(--primary)">${dp}</span>`).join('') + '</div>' : ''}
                </div>
            </div>
        `).join('');
    } catch {
        document.getElementById('pipelineExplain').innerHTML = '<p style="color:var(--text-3)">Failed to load pipeline info</p>';
    }
}

// ================================================================
//  SETTINGS
// ================================================================
function initSettings() {
    document.getElementById('saveSettingsBtn').addEventListener('click', saveSettings);
    loadSettings();
}

async function loadSettings() {
    try {
        const res = await fetch(`${API}/settings`);
        const s = await res.json();
        if (s.min_str) document.getElementById('sMinSTR').value = s.min_str;
        if (s.min_success) document.getElementById('sMinSuccess').value = s.min_success;
        if (s.min_advantage) document.getElementById('sMinAdvantage').value = s.min_advantage;
        if (s.pool_size) document.getElementById('sPoolSize').value = s.pool_size;
        if (s.headless !== undefined) document.getElementById('sHeadless').checked = s.headless !== 'false';
        if (s.default_marketplace) document.getElementById('sDefaultMP').value = s.default_marketplace;
        if (s.ebay_api_key) document.getElementById('sEbayKey').value = s.ebay_api_key;
        if (s.amazon_api_key) document.getElementById('sAmazonKey').value = s.amazon_api_key;
        if (s.serper_api_key) document.getElementById('sSerperKey').value = s.serper_api_key;
    } catch { /* defaults fine */ }
}

async function saveSettings() {
    const payload = {
        min_str: document.getElementById('sMinSTR').value,
        min_success: document.getElementById('sMinSuccess').value,
        min_advantage: document.getElementById('sMinAdvantage').value,
        pool_size: document.getElementById('sPoolSize').value,
        headless: document.getElementById('sHeadless').checked ? 'true' : 'false',
        default_marketplace: document.getElementById('sDefaultMP').value,
        ebay_api_key: document.getElementById('sEbayKey').value,
        amazon_api_key: document.getElementById('sAmazonKey').value,
        serper_api_key: document.getElementById('sSerperKey').value,
    };
    try {
        const res = await fetch(`${API}/settings`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ settings: payload }),
        });
        if (!res.ok) throw new Error('Save failed');
        document.getElementById('saveConfirm').style.display = 'inline';
        setTimeout(() => document.getElementById('saveConfirm').style.display = 'none', 2500);
        toast('Settings saved', 'success');
    } catch {
        toast('Failed to save settings', 'error');
    }
}

// ================================================================
//  CSV EXPORT
// ================================================================
function exportCSV() {
    const table = document.getElementById('scanResultsBody');
    if (!table || !table.rows.length) { toast('No data to export', 'error'); return; }
    const headers = ['Product', 'eBay Price', 'Amazon Price', 'Margin', 'ROI', 'STR%', 'Risk'];
    let csv = headers.join(',') + '\n';
    table.querySelectorAll('tr').forEach(row => {
        const cells = row.querySelectorAll('td');
        if (cells.length < 7) return;
        const vals = Array.from(cells).slice(0, 7).map(c => '"' + (c.textContent || '').trim().replace(/"/g, '""') + '"');
        csv += vals.join(',') + '\n';
    });
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'arbitrage_candidates.csv';
    a.click(); URL.revokeObjectURL(url);
    toast('CSV downloaded', 'success');
}

// ================================================================
//  TOAST
// ================================================================
function toast(msg, type = 'info') {
    const container = document.getElementById('toastContainer');
    const icon = type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : 'fa-info-circle';
    const t = document.createElement('div');
    t.className = `toast ${type}`;
    t.innerHTML = `<i class="fas ${icon}"></i><span>${msg}</span>`;
    container.appendChild(t);
    setTimeout(() => { t.style.opacity = '0'; setTimeout(() => t.remove(), 300); }, 3500);
}

// ================================================================
//  HELPERS
// ================================================================
function truncate(str, len) { return str && str.length > len ? str.slice(0, len) + '…' : str || ''; }
function capitalize(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : ''; }
function formatDate(d) {
    if (!d) return '--';
    const dt = new Date(d);
    return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}
