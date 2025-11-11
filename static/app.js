const API = {
	live: (page, pageSize) => `/api/liveData?page=${page}&pageSize=${pageSize}&sinceSeconds=60`,
	uploadCsv: `/api/uploadCsv`,
	runModel: `/api/runModel`,
	clear: `/api/clearLocalData`,
};

// Navigation
document.querySelectorAll('.nav-btn').forEach(btn=>{
	btn.addEventListener('click', ()=>{
		document.querySelectorAll('.nav-btn').forEach(b=>b.classList.remove('active'));
		btn.classList.add('active');
		const tgt = btn.dataset.target;
		document.querySelectorAll('.page').forEach(p=>p.classList.remove('visible'));
		document.getElementById(tgt).classList.add('visible');
	});
});

// Live table state
let page = 1;
let pageSize = 100;
let refreshSec = 5;
let timer = null;

const tableBody = document.getElementById('tableBody');
const pageInfo = document.getElementById('pageInfo');
const statusDot = document.getElementById('status-dot');
const statusText = document.getElementById('status-text');
const lastUpdateText = document.getElementById('lastUpdateText');

function setStatus(connected, serialStatus){
	statusDot.classList.remove('connected','disconnected');
	statusDot.classList.add(connected ? 'connected' : 'disconnected');
	statusText.textContent = connected ? `Connected (${serialStatus})` : `No live input (${serialStatus})`;
}

async function fetchLive() {
	const res = await fetch(API.live(page, pageSize));
	const data = await res.json();
	renderTable(data.rows);
	pageInfo.textContent = `Page ${data.page} • ${data.total} total`;
	setStatus(data.connected, data.serialStatus);
	lastUpdateText.textContent = data.lastUpdate ? `Last live update: ${new Date(data.lastUpdate).toLocaleString()}` : 'No data yet';
	updateCharts(data.stats);
}

function renderTable(rows){
	tableBody.innerHTML = '';
	for (const r of rows){
		const tr = document.createElement('tr');
		const label = (r.label||'').toLowerCase();
		if (label) tr.classList.add(label);
		tr.innerHTML = `
			<td>${r.timestamp_iso ? new Date(r.timestamp_iso).toLocaleString() : ''}</td>
			<td>${r.source_id ?? ''}</td>
			<td>${r.rssi_dbm ?? ''}</td>
			<td>${(r.payload ?? '').toString().slice(0,64)}</td>
			<td>${r.pkt_count ?? ''}</td>
			<td>${r.crc ?? ''}</td>
			<td>${(r.label ?? '').toString().toUpperCase()}</td>
		`;
		tableBody.appendChild(tr);
	}
}

document.getElementById('prevPage').onclick = ()=>{ page = Math.max(1, page-1); fetchLive(); };
document.getElementById('nextPage').onclick = ()=>{ page += 1; fetchLive(); };

const refreshRange = document.getElementById('refreshRange');
const refreshValue = document.getElementById('refreshValue');
refreshRange.oninput = ()=>{
	refreshSec = parseInt(refreshRange.value, 10);
	refreshValue.textContent = `${refreshSec}s`;
	if (timer) { clearInterval(timer); }
	timer = setInterval(fetchLive, refreshSec * 1000);
};

// Graphs
let rateChart, rssiChart, labelChart;
const rateCtx = document.getElementById('rateChart');
const rssiCtx = document.getElementById('rssiChart');
const labelCtx = document.getElementById('labelChart');

function initCharts(){
	rateChart = new Chart(rateCtx, {
		type: 'line',
		data: { labels: [], datasets: [{ label: 'Packets/sec', data: [], tension: .3, borderColor: '#7c83ff', fill:false }]},
		options: { animation:false, scales:{ y:{ beginAtZero:true }}}
	});
	rssiChart = new Chart(rssiCtx, {
		type: 'line',
		data: { labels: [], datasets: [{ label: 'Avg RSSI', data: [], tension: .3, borderColor: '#34d399', fill:false }]},
		options: { animation:false }
	});
	labelChart = new Chart(labelCtx, {
		type: 'bar',
		data: { labels: ['safe','medium','alert'], datasets: [{ label:'Count', data:[0,0,0], backgroundColor: ['#16a34a','#f59e0b','#ef4444'] }]},
		options: { animation:false, scales:{ y:{ beginAtZero:true }}}
	});
}

let graphRefreshSec = 5;
const graphRange = document.getElementById('graphRefreshRange');
const graphValue = document.getElementById('graphRefreshValue');
let graphTimer = null;
graphRange.oninput = ()=>{
	graphRefreshSec = parseInt(graphRange.value, 10);
	graphValue.textContent = `${graphRefreshSec}s`;
	if (graphTimer) clearInterval(graphTimer);
	graphTimer = setInterval(fetchLive, graphRefreshSec * 1000);
};

function updateCharts(stats){
	const ts = new Date().toLocaleTimeString();
	// Packet rate
	pushPoint(rateChart, ts, stats.packetRate ?? 0);
	// Avg RSSI
	pushPoint(rssiChart, ts, stats.avgRssi ?? 0);
	// Labels
	const lbl = stats.labels || { safe:0, medium:0, alert:0 };
	labelChart.data.datasets[0].data = [lbl.safe||0, lbl.medium||0, lbl.alert||0];
	labelChart.update();
}

function pushPoint(chart, label, value){
	const maxPoints = 50;
	chart.data.labels.push(label);
	chart.data.datasets[0].data.push(value);
	if (chart.data.labels.length > maxPoints){
		chart.data.labels.shift();
		chart.data.datasets[0].data.shift();
	}
	chart.update();
}

// CSV Upload
document.getElementById('uploadBtn').onclick = async ()=>{
	const f = document.getElementById('csvFile').files[0];
	if (!f){ alert('Choose a CSV first.'); return; }
	const fd = new FormData();
	fd.append('file', f);
	const res = await fetch(API.uploadCsv, { method:'POST', body: fd });
	const data = await res.json();
	if (data.error){ alert(data.error); return; }
	document.getElementById('csvPreview').textContent = JSON.stringify(data.preview, null, 2);
	fetchLive();
};

// Model Testing
const featureKeys = ["wifi_rssi","rfm_rssi","rf_noise_floor","delta_rssi","rssi_entropy","rssi_variance","rf_noise_rms","gas_rate","temp_humidity_index","rfm_rssi_mean","rfm_rssi_std"];
const testForm = document.getElementById('testForm');
featureKeys.forEach(k=>{
	const input = document.createElement('input');
	input.type = 'number';
	input.step = 'any';
	input.placeholder = k;
	input.dataset.key = k;
	testForm.appendChild(input);
});
document.getElementById('runModelBtn').onclick = async ()=>{
	const payload = {};
	testForm.querySelectorAll('input').forEach(inp=>{
		if (inp.value !== '') payload[inp.dataset.key] = parseFloat(inp.value);
	});
	const res = await fetch(API.runModel, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
	const data = await res.json();
	document.getElementById('testResult').textContent = JSON.stringify(data, null, 2);
};

// Control
document.getElementById('clearBtn').onclick = async ()=>{
	await fetch(API.clear, { method:'POST' });
	await fetchLive();
};

// Boot
initCharts();
refreshRange.oninput();
graphRange.oninput();
fetchLive();
timer = setInterval(fetchLive, refreshSec * 1000);
graphTimer = setInterval(fetchLive, graphRefreshSec * 1000);

