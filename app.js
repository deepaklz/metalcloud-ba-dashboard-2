const COLORS=['#4f46e5','#7c3aed','#0891b2','#059669','#d97706','#dc2626','#db2777','#0d9488','#65a30d','#ea580c'];
const fmt=v=>v>=1e7?`₹${(v/1e7).toFixed(2)}Cr`:v>=1e5?`₹${(v/1e5).toFixed(1)}L`:`₹${Math.round(v).toLocaleString('en-IN')}`;
const fmtS=v=>v>=1e7?`${(v/1e7).toFixed(1)}Cr`:v>=1e5?`${(v/1e5).toFixed(1)}L`:Math.round(v).toLocaleString('en-IN');
const drill=(t,v='')=>window.open(`/drill.html?type=${encodeURIComponent(t)}&value=${encodeURIComponent(v)}${getFilterParams() ? '&' + getFilterParams().substring(1) : ''}`,'_blank');
Chart.defaults.color='#94a3b8';Chart.defaults.borderColor='#e2e8f0';Chart.defaults.font.family='Inter';

// ── DATE FILTER STATE ────────────────────────────────────────────────────────
let activeQuickFilter = '';
let activeStartDate = '';
let activeEndDate = '';

function getFilterParams() {
  const params = new URLSearchParams();
  if (activeQuickFilter) params.append('quick_filter', activeQuickFilter);
  if (activeStartDate) params.append('start_date', activeStartDate);
  if (activeEndDate) params.append('end_date', activeEndDate);
  const str = params.toString();
  return str ? '?' + str : '';
}

function destroyChart(el) {
  const chartInstance = Chart.getChart(el);
  if (chartInstance) {
    chartInstance.destroy();
  }
}

// ── CUSTOM IN-BAR LABELS PLUGIN ──────────────────────────────────────────────
const barLabelsPlugin = {
  id: 'barLabels',
  afterDatasetsDraw(chart) {
    const {ctx} = chart;
    ctx.save();
    ctx.font = 'bold 10px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    chart.data.datasets.forEach((dataset, i) => {
      const meta = chart.getDatasetMeta(i);
      meta.data.forEach((bar, index) => {
        const val = dataset.data[index];
        if (val === 0 || val == null) return;
        
        const isHorizontal = chart.config.options.indexAxis === 'y';
        const labelText = typeof val === 'number' && val >= 1000 ? fmtS(val) : String(val);

        let posX, posY;
        if (isHorizontal) {
          posX = bar.x - 18;
          if (posX < bar.base + 22) {
            posX = bar.x + 18;
            ctx.fillStyle = '#64748b'; // dark text if outside
          } else {
            ctx.fillStyle = '#ffffff'; // white text if inside
          }
          posY = bar.y;
        } else {
          posX = bar.x;
          posY = bar.y + 10;
          if (posY > bar.base - 18) {
            posY = bar.y - 10;
            ctx.fillStyle = '#64748b';
          } else {
            ctx.fillStyle = '#ffffff';
          }
        }
        ctx.fillText(labelText, posX, posY);
      });
    });
    ctx.restore();
  }
};

// ── NAV ──────────────────────────────────────────────────────────────────────
document.querySelectorAll('nav button').forEach(btn=>{
  btn.addEventListener('click',()=>{
    document.querySelectorAll('nav button').forEach(b=>b.classList.remove('active'));
    document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.page).classList.add('active');
  });
});

// ── OVERVIEW PAGE ────────────────────────────────────────────────────────────
async function loadOverview(){
  const query = getFilterParams();
  const [kpis,monthly,stages,lost,sp,closing,customers,leads,lic]=await Promise.all([
    fetch('/api/kpis' + query).then(r=>r.json()),
    fetch('/api/monthly-revenue' + query).then(r=>r.json()),
    fetch('/api/all-stages' + query).then(r=>r.json()),
    fetch('/api/lost-reasons' + query).then(r=>r.json()),
    fetch('/api/salesperson-performance' + query).then(r=>r.json()),
    fetch('/api/deals-closing' + query).then(r=>r.json()),
    fetch('/api/top-customers' + query).then(r=>r.json()),
    fetch('/api/lead-sources' + query).then(r=>r.json()),
    fetch('/api/license-type' + query).then(r=>r.json()),
  ]);

  // KPI Cards
  const kpiDefs=[
    {id:'kSales',label:'Sales in Period',val:fmt(kpis.salesThisMonth),sub:`${kpis.salesDealsCount} deals closed`,delta:`${kpis.salesDealsCount} deals`,cls:'delta-up',type:'salesMonth'},
    {id:'kPipeline',label:'Pipeline Value',val:fmt(kpis.pipelineValue),sub:`${kpis.openDealsCount} active deals`,delta:`${kpis.openDealsCount} open`,cls:'delta-up',type:'pipeline'},
    {id:'kWin',label:'Win Rate',val:`${kpis.winRate}%`,sub:`${kpis.totalDeals} total deals`,delta:'',cls:'',type:'winRate'},
    {id:'kAov',label:'Avg Order Value',val:fmt(kpis.avgOrderValue),sub:'per client transaction',delta:'',cls:'',type:'customers'},
    {id:'kCust',label:'Unique Customers',val:kpis.uniqueCustomers,sub:'active client base',delta:'',cls:'',type:'customers'},
    {id:'kClose',label:'Deals Closing',val:kpis.dealsClosingThisMonth,sub:'closing in scope',delta:'High priority',cls:'delta-warn',type:'dealsClosing'},
    {id:'kOut',label:'Outstanding',val:fmt(kpis.outstanding),sub:'pending collection',delta:'Needs action',cls:'delta-down',type:'outstanding'},
    {id:'kCycle',label:'Avg Sales Cycle',val:`${kpis.avgSalesCycleDays}d`,sub:'days to close',delta:'',cls:'',type:'winRate'},
  ];
  document.getElementById('kpiRow').innerHTML=kpiDefs.map(k=>`
    <div class="kpi-card" onclick="drill('${k.type}')">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-value" style="color:var(--accent)">${k.val}</div>
      <div class="kpi-sub">${k.sub}</div>
      ${k.delta?`<div class="kpi-delta ${k.cls}">${k.delta}</div>`:''}
    </div>`).join('');

  // Revenue Bar Chart
  const revCtx=document.getElementById('revenueChart');
  destroyChart(revCtx);
  new Chart(revCtx,{type:'bar',data:{
    labels:monthly.map(d=>d.month),
    datasets:[{label:'Revenue',data:monthly.map(d=>d.revenue),backgroundColor:monthly.map((_,i)=>i===monthly.length-1?'#4f46e5':'#c7d2fe'),borderRadius:5,borderWidth:0}]
  },options:{responsive:true,onClick:(_,els)=>{if(els[0])drill('stage','Closed Won');},plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>`₹${c.raw.toLocaleString('en-IN')}`}}},scales:{y:{ticks:{callback:v=>fmtS(v)},grid:{color:'#f1f5f9'}},x:{grid:{display:false}}}},plugins:[barLabelsPlugin]});

  // All Stages Funnel
  const funnelDiv=document.getElementById('stagesFunnel');
  const fColors={'Closed Lost':'#fee2e2','Closed Won':'#dcfce7','Pending Demonstration':'#fef3c7','Quote Sent':'#dbeafe','Successful Implementation':'#d1fae5','Proposal Preparation':'#ede9fe','Site Survey':'#fce7f3','Payment Received':'#cffafe','PO Approved':'#e0f2fe','Development in Progress':'#fef9c3','Implementation Initiated':'#f0fdf4','Monitoring':'#ecfdf5','Data Collection':'#f0f9ff','Scope Finalisation':'#fdf4ff','Diagnostic and Dashboard in Progress':'#fff7ed','PO-Received':'#e0e7ff','Awaiting Advance':'#fdf2f8'};
  if (stages.length === 0) {
    funnelDiv.innerHTML = `<div style="text-align:center;padding:20px;color:var(--muted)">No deals found in this range.</div>`;
  } else {
    funnelDiv.innerHTML=stages.map(s=>`
      <div class="funnel-step" onclick="drill('stage','${s.stage.replace(/'/g,"\\'")}')">
        <div class="funnel-label">${s.stage.length>22?s.stage.slice(0,22)+'…':s.stage}</div>
        <div class="funnel-bar-wrap">
          <div class="funnel-bar-fill" style="width:${Math.max(s.count/stages[0].count*100,2)}%;background:${fColors[s.stage]||'#e0e7ff'}">
            <span style="color:#334155">${s.count}</span>
          </div>
        </div>
        <div class="funnel-count">${s.count}</div>
      </div>`).join('');
  }

  // Lost Reasons
  const lostCtx=document.getElementById('lostChart');
  destroyChart(lostCtx);
  new Chart(lostCtx,{type:'bar',data:{
    labels:lost.map(d=>d.reason.length>28?d.reason.slice(0,28)+'…':d.reason),
    datasets:[{data:lost.map(d=>d.count),backgroundColor:['#dc2626','#d97706','#4f46e5','#0891b2','#7c3aed','#059669'],borderRadius:5,borderWidth:0}]
  },options:{indexAxis:'y',responsive:true,onClick:(_,els)=>{const i=els[0]?.index;if(i!=null)drill('lostReason',lost[i].reason);},plugins:{legend:{display:false}},scales:{x:{grid:{color:'#f1f5f9'}},y:{grid:{display:false},ticks:{font:{size:11}}}}},plugins:[barLabelsPlugin]});

  // Lead Sources Doughnut
  const leadCtx=document.getElementById('leadChart');
  destroyChart(leadCtx);
  new Chart(leadCtx,{type:'doughnut',data:{
    labels:leads.map(d=>d.source),
    datasets:[{data:leads.map(d=>d.count),backgroundColor:COLORS,borderWidth:2,borderColor:'#fff',hoverOffset:6}]
  },options:{responsive:true,onClick:(_,els)=>{const i=els[0]?.index;if(i!=null)drill('leadSource',leads[i].source);},plugins:{legend:{position:'bottom',labels:{font:{size:10},padding:8,boxWidth:10}}}}});

  // License Type Doughnut
  const licCtx=document.getElementById('licChart');
  destroyChart(licCtx);
  new Chart(licCtx,{type:'doughnut',data:{
    labels:lic.map(d=>d.type),
    datasets:[{data:lic.map(d=>d.count),backgroundColor:['#4f46e5','#059669'],borderWidth:2,borderColor:'#fff',hoverOffset:6}]
  },options:{responsive:true,onClick:(_,els)=>{const i=els[0]?.index;if(i!=null)drill('licenseType',lic[i].type);},plugins:{legend:{position:'bottom',labels:{font:{size:11},padding:10}}}}});

  // Salesperson Progress
  if (sp.length === 0) {
    document.getElementById('spList').innerHTML = `<div style="text-align:center;padding:20px;color:var(--muted)">No transactions in scope.</div>`;
  } else {
    const maxRev=sp[0]?.revenue||1;
    document.getElementById('spList').innerHTML=sp.slice(0,8).map((p,i)=>`
      <div class="progress-item" style="cursor:pointer" onclick="drill('salesperson','${p.name.replace(/'/g,"\\'")}')">
        <div class="progress-hd"><span style="font-weight:600;font-size:12px">${p.name}</span><span style="color:${COLORS[i%10]};font-weight:700;font-size:12px">${fmt(p.revenue)} <span style="color:var(--muted);font-weight:400">(${p.deals})</span></span></div>
        <div class="progress-bar"><div class="progress-fill" style="width:${(p.revenue/maxRev*100).toFixed(1)}%;background:${COLORS[i%10]}"></div></div>
      </div>`).join('');
  }

  // Top Customers Bar
  const custCtx=document.getElementById('custChart');
  destroyChart(custCtx);
  const topC=customers.slice(0,8);
  new Chart(custCtx,{type:'bar',data:{
    labels:topC.map(d=>d.customer.length>16?d.customer.slice(0,16)+'…':d.customer),
    datasets:[{data:topC.map(d=>d.totalAmount),backgroundColor:COLORS,borderRadius:5,borderWidth:0}]
  },options:{indexAxis:'y',responsive:true,onClick:(_,els)=>{const i=els[0]?.index;if(i!=null)drill('topCustomer',topC[i].customer);},plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>`₹${c.raw.toLocaleString('en-IN')}`}}},scales:{x:{ticks:{callback:v=>fmtS(v)},grid:{color:'#f1f5f9'}},y:{grid:{display:false},ticks:{font:{size:11}}}}},plugins:[barLabelsPlugin]});

  // Deals Closing Table
  const stBadge=s=>s.includes('Demonstration')?'b-pending':s.includes('Won')?'b-won':'b-pending';
  document.getElementById('closingDealsCount').textContent = `${closing.length} Active`;
  if (closing.length === 0) {
    document.getElementById('closingTbody').innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--muted)">No upcoming closures in range.</td></tr>`;
  } else {
    document.getElementById('closingTbody').innerHTML=closing.map(d=>`
      <tr onclick="drill('dealsClosing')">
        <td>${d.dealName}</td><td style="color:var(--muted)">${d.customer}</td>
        <td>${d.owner}</td>
        <td><span class="badge ${stBadge(d.stage)}">${d.stage.length>22?d.stage.slice(0,22)+'…':d.stage}</span></td>
        <td style="color:var(--green);font-weight:700">${d.probability}%</td>
        <td style="color:var(--amber)">${d.closingDate||'—'}</td>
      </tr>`).join('');
  }

  // Deals Closed Table
  const closedTbody = document.getElementById('closedTbody');
  if (closedTbody) {
    const closed = await fetch('/api/deals-closed' + query).then(r => r.json());
    document.getElementById('closedDealsCount').textContent = `${closed.length} Won`;
    if (closed.length === 0) {
      closedTbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--muted)">No closed sales won in range.</td></tr>`;
    } else {
      closedTbody.innerHTML = closed.map(d => `
        <tr onclick="drill('salesMonth')">
          <td>${d.dealName}</td>
          <td style="color:var(--muted)">${d.customer}</td>
          <td>${d.owner}</td>
          <td class="amt" style="font-weight:600;color:var(--green)">${fmt(d.amount)}</td>
          <td style="color:var(--muted)">${d.closingDate || '—'}</td>
        </tr>`).join('');
    }
  }
}

// ── SALES FUNNEL PAGE ────────────────────────────────────────────────────────
async function loadSalesFunnel(){
  const query = getFilterParams();
  const [funnel,pipeline]=await Promise.all([
    fetch('/api/sales-funnel' + query).then(r=>r.json()),
    fetch('/api/pipeline-stages' + query).then(r=>r.json()),
  ]);
  const steps=funnel.steps;
  if (steps.length === 0 || steps[0].count === 0) {
    document.getElementById('convRateDisplay').textContent = `0%`;
    document.getElementById('funnelSteps').innerHTML = `<div style="text-align:center;padding:20px;color:var(--muted)">No conversions recorded.</div>`;
  } else {
    const maxC=steps[0].count;
    document.getElementById('convRateDisplay').textContent=`${funnel.totalConversionRate}%`;
    document.getElementById('funnelSteps').innerHTML=steps.map((s,i)=>`
      <div style="margin-bottom:18px">
        <div style="display:flex;justify-content:space-between;margin-bottom:5px;font-size:12px;font-weight:600">
          <span onclick="drill('salesFunnel','${s.step.replace(/'/g,"\\'")}')" style="cursor:pointer;color:var(--accent)">${s.step}</span>
          <span style="font-weight:700">${s.count} <span style="font-weight:400;color:var(--muted);font-size:11px">(${s.stepConversionRate}% conversion)</span></span>
        </div>
        <div class="progress-bar"><div class="progress-fill" style="width:${(s.count/maxC*100).toFixed(1)}%;background:${COLORS[i%10]}"></div></div>
      </div>`).join('');
  }

  // Pipeline detail table
  if (pipeline.length === 0) {
    document.getElementById('pipelineTbody').innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--muted)">No active pipeline deals in range.</td></tr>`;
  } else {
    document.getElementById('pipelineTbody').innerHTML=pipeline.map(d=>`
      <tr onclick="drill('stage','${d.stage.replace(/'/g,"\\'")}')">
        <td>${d.dealName}</td><td style="color:var(--muted)">${d.customer}</td>
        <td>${d.owner}</td><td><span class="badge b-active">${d.stage.length>22?d.stage.slice(0,22)+'…':d.stage}</span></td>
        <td class="amt" style="font-weight:700">${fmt(d.amount)}</td>
      </tr>`).join('');
  }
}

// ── MARKETING PAGE ───────────────────────────────────────────────────────────
async function loadMarketing(){
  const query = getFilterParams();
  const [mkt,demos,sources]=await Promise.all([
    fetch('/api/marketing-leads' + query).then(r=>r.json()),
    fetch('/api/monthly-demos' + query).then(r=>r.json()),
    fetch('/api/lead-source-detail' + query).then(r=>r.json()),
  ]);

  // Lead Conversion Chart
  const mktCtx=document.getElementById('mktChart');
  destroyChart(mktCtx);
  document.getElementById('mktLeadsCount').textContent=mkt.leadsCreated;
  document.getElementById('mktDemosCount').textContent=mkt.demosScheduled;
  document.getElementById('mktSalesCount').textContent=mkt.salesClosed;
  document.getElementById('mktConvRate').textContent=`${mkt.overallConversionRate}%`;

  new Chart(mktCtx,{type:'bar',data:{
    labels:['Leads Created','Demos Scheduled','Sales Closed (PO)'],
    datasets:[{data:[mkt.leadsCreated,mkt.demosScheduled,mkt.salesClosed],backgroundColor:['#4f46e5','#7c3aed','#059669'],borderRadius:6,borderWidth:0}]
  },options:{responsive:true,onClick:(_,els)=>{if(els[0])drill('leadSource');},plugins:{legend:{display:false}},scales:{y:{grid:{color:'#f1f5f9'}},x:{grid:{display:false}}}},plugins:[barLabelsPlugin]});

  // Demos Chart
  const demoCtx=document.getElementById('demosChart');
  destroyChart(demoCtx);
  new Chart(demoCtx,{type:'bar',data:{
    labels:demos.map(d=>d.month),
    datasets:[{label:'Demos Scheduled',data:demos.map(d=>d.count),backgroundColor:'#7c3aed',borderRadius:5,borderWidth:0}]
  },options:{responsive:true,onClick:(_,els)=>{const i=els[0]?.index;if(i!=null)drill('demoMonth',demos[i].month);},plugins:{legend:{display:false}},scales:{y:{grid:{color:'#f1f5f9'}},x:{grid:{display:false}}}},plugins:[barLabelsPlugin]});

  // Lead Sources Table
  if (sources.length === 0) {
    document.getElementById('leadConvBody').innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--muted)">No lead data available.</td></tr>`;
  } else {
    document.getElementById('leadConvBody').innerHTML=sources.map(s=>`
      <tr onclick="drill('leadSource','${s.source.replace(/'/g,"\\'")}')">
        <td style="font-weight:700">${s.source}</td>
        <td>${s.leads}</td><td>${s.demoRate}%</td>
        <td>${s.demos}</td><td>${s.saleRate}%</td>
      </tr>`).join('');
  }
}

// ── RENEWALS PAGE ────────────────────────────────────────────────────────────
async function loadRenewals(){
  const query = getFilterParams();
  const [invoiceRev, renewalsDone, upcoming] = await Promise.all([
    fetch('/api/monthly-revenue-invoice' + query).then(r=>r.json()),
    fetch('/api/renewals-done' + query).then(r=>r.json()),
    fetch('/api/upcoming-renewals' + query).then(r=>r.json()),
  ]);

  // Renewal KPIs Scorecard calculations
  const totalDoneCount = renewalsDone.reduce((a, d) => a + d.count, 0);
  const totalUpcomingCount = upcoming.reduce((a, d) => a + d.count, 0);
  const totalDoneRevenue = invoiceRev.reduce((a, d) => a + d.revenue, 0);
  
  const renewalKpis = [
    { label: 'Renewal Revenue Done', val: fmt(totalDoneRevenue), sub: 'Invoice Date in scope', type: 'renewalsCompleted' },
    { label: 'Renewals Completed', val: totalDoneCount, sub: `${totalDoneCount} client licenses renewed`, type: 'renewalsCompleted' },
    { label: 'Upcoming Renewals', val: totalUpcomingCount, sub: 'Eligible upcoming licenses', type: 'upcomingRenewals' },
    { label: 'Renewal Pipeline Value', val: fmt(totalUpcomingCount * 35000), sub: 'Est upcoming contract value', type: 'renewalPipeline' }
  ];
  
  document.getElementById('renewalKpiRow').innerHTML = renewalKpis.map(k => `
    <div class="kpi-card" onclick="drill('${k.type}')">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-value" style="color:var(--amber)">${k.val}</div>
      <div class="kpi-sub">${k.sub}</div>
    </div>`).join('');

  // Chart 1: Monthly Revenue (Invoice Date)
  const invCtx = document.getElementById('monthlyInvoiceRevChart');
  destroyChart(invCtx);
  new Chart(invCtx, {
    type: 'bar',
    data: {
      labels: invoiceRev.map(d => d.month),
      datasets: [{
        label: 'Revenue',
        data: invoiceRev.map(d => d.revenue),
        backgroundColor: '#d97706',
        borderRadius: 5,
        borderWidth: 0
      }]
    },
    options: {
      responsive: true,
      onClick: (_, els) => {
        const i = els[0]?.index;
        if (i != null) drill('renewalsCompleted', invoiceRev[i].month);
      },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: c => `₹${c.raw.toLocaleString('en-IN')}` } }
      },
      scales: {
        y: { ticks: { callback: v => fmtS(v) }, grid: { color: '#f1f5f9' } },
        x: { grid: { display: false } }
      }
    },
    plugins: [barLabelsPlugin]
  });

  // Chart 2: Month Wise Renewal Done
  const doneCtx = document.getElementById('renewalDoneChart');
  destroyChart(doneCtx);
  new Chart(doneCtx, {
    type: 'bar',
    data: {
      labels: renewalsDone.map(d => d.month),
      datasets: [{
        label: 'Renewals Done',
        data: renewalsDone.map(d => d.count),
        backgroundColor: '#f59e0b',
        borderRadius: 5,
        borderWidth: 0
      }]
    },
    options: {
      responsive: true,
      onClick: (_, els) => {
        const i = els[0]?.index;
        if (i != null) drill('renewalsCompleted', renewalsDone[i].month);
      },
      plugins: {
        legend: { display: false }
      },
      scales: {
        y: { grid: { color: '#f1f5f9' } },
        x: { grid: { display: false } }
      }
    },
    plugins: [barLabelsPlugin]
  });

  // Chart 3: Monthwise Upcoming Renewals
  const upCtx = document.getElementById('upcomingRenewalsChart');
  destroyChart(upCtx);
  new Chart(upCtx, {
    type: 'bar',
    data: {
      labels: upcoming.map(d => d.month),
      datasets: [{
        label: 'Upcoming Renewals',
        data: upcoming.map(d => d.count),
        backgroundColor: '#f59e0b',
        borderRadius: 5,
        borderWidth: 0
      }]
    },
    options: {
      responsive: true,
      onClick: (_, els) => {
        const i = els[0]?.index;
        if (i != null) drill('upcomingRenewals', upcoming[i].month);
      },
      plugins: {
        legend: { display: false }
      },
      scales: {
        y: { grid: { color: '#f1f5f9' } },
        x: { grid: { display: false } }
      }
    },
    plugins: [barLabelsPlugin]
  });
}

// ── FOLLOW-UPS PAGE ──────────────────────────────────────────────────────────
async function loadFollowups(){
  const query = getFilterParams();
  const [fu,overdue]=await Promise.all([
    fetch('/api/follow-ups' + query).then(r=>r.json()),
    fetch('/api/overdue-deals' + query).then(r=>r.json()),
  ]);
  
  document.getElementById('fuKpiRow').innerHTML=[
    {label:"Completed Follow-ups",val:fu.completedToday,type:'followupsCompleted'},
    {label:"Today's Planned Follow-ups",val:fu.plannedToday,type:'followupsPlannedToday'},
    {label:"Tomorrow's Planned Follow-ups",val:fu.plannedTomorrow,type:'followupsPlannedTomorrow'},
    {label:'Pending Follow-ups',val:fu.pending,type:'followupsPending'},
  ].map(k=>`<div class="kpi-card" onclick="drill('${k.type}')">
    <div class="kpi-label">${k.label}</div>
    <div class="kpi-value" style="color:${k.val===0?'var(--muted)':k.val>100?'var(--red)':'var(--accent)'}">${k.val}</div>
  </div>`).join('');

  // Overdue table
  document.getElementById('overdueTotal').textContent=`${overdue.total} records`;
  if (overdue.records.length === 0) {
    document.getElementById('overdueTbody').innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--muted)">No overdue follow-ups found.</td></tr>`;
  } else {
    document.getElementById('overdueTbody').innerHTML=overdue.records.map(r=>`
      <tr onclick="drill('overdue')">
        <td>${r.dealName}</td><td style="color:var(--muted)">${r.customer}</td>
        <td>${r.owner}</td><td><span class="badge b-pending">${r.stage.length>20?r.stage.slice(0,20)+'…':r.stage}</span></td>
        <td style="color:var(--red);font-weight:600">${r.nextFollowUp||'—'}</td>
      </tr>`).join('');
  }
}

// ── REVENUE AT RISK PAGE ─────────────────────────────────────────────────────
async function loadRevenueAtRisk() {
  const query = getFilterParams();
  const res = await fetch('/api/revenue-at-risk' + query).then(r => r.json());
  
  // KPI scorecards
  const riskKpis = [
    { label: 'Total Revenue at Risk', val: fmt(res.totalRiskValue), sub: `${res.totalRiskCount} Deals Stalled`, type: 'riskAll' },
    { label: 'Overdue Follow-ups', val: res.overdueFollowups, sub: 'Next follow-up date in past', type: 'riskOverdue' },
    { label: 'Overdue Closing Dates', val: res.overdueClosing, sub: 'Target closing date in past', type: 'riskOverdue' },
    { label: 'Idle Deals (> 15 Days)', val: res.idleDeals, sub: 'No communication logged', type: 'riskIdle' }
  ];
  
  document.getElementById('riskKpiRow').innerHTML = riskKpis.map(k => `
    <div class="kpi-card" onclick="drill('${k.type}')">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-value" style="color:var(--red)">${k.val}</div>
      <div class="kpi-sub">${k.sub}</div>
    </div>`).join('');
    
  // Stalled table
  document.getElementById('riskDealsCount').textContent = `${res.totalRiskCount} Stalled Deals`;
  const tbody = document.getElementById('riskDealsTbody');
  if (res.records.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--muted)">No stalled or at-risk deals found.</td></tr>`;
  } else {
    tbody.innerHTML = res.records.map(r => `
      <tr onclick="drill('stage', '${r.stage.replace(/'/g, "\\'")}')">
        <td>${r.dealName}</td>
        <td style="color:var(--muted)">${r.customer}</td>
        <td>${r.owner}</td>
        <td><span class="badge b-active">${r.stage}</span></td>
        <td style="color:var(--red);font-weight:600">${fmt(r.amount)}</td>
        <td style="color:var(--muted)">${r.closingDate}</td>
        <td style="color:var(--amber);font-weight:700">${r.reason}</td>
      </tr>`).join('');
  }

  // Dynamic storytelling & prescriptive POC actions rendering
  const workedList = document.getElementById('storyWorked');
  if (workedList) {
    if (res.workedStories && res.workedStories.length > 0) {
      workedList.innerHTML = res.workedStories.map(s => `
        <li><div class="story-bullet">✓</div>${s}</li>
      `).join('');
    } else {
      workedList.innerHTML = `<li><div class="story-bullet">✓</div>No success stories available for this range.</li>`;
    }
  }
  
  const didntList = document.getElementById('storyDidnt');
  if (didntList) {
    if (res.didntStories && res.didntStories.length > 0) {
      didntList.innerHTML = res.didntStories.map(s => `
        <li><div class="story-bullet">✗</div>${s}</li>
      `).join('');
    } else {
      didntList.innerHTML = `<li><div class="story-bullet">✗</div>No stagnation stories logged in this range.</li>`;
    }
  }
  
  const recBody = document.getElementById('riskRecommendations');
  if (recBody) {
    if (res.recommendations && res.recommendations.length > 0) {
      recBody.innerHTML = res.recommendations.map(s => `
        <div class="rec-item">
          ${s}
        </div>
      `).join('');
    } else {
      recBody.innerHTML = `<div class="rec-item">No urgent POC recovery actions required for this range.</div>`;
    }
  }
}

// ── RELOAD ORCHESTRATION ─────────────────────────────────────────────────────
async function reloadAll() {
  await Promise.all([
    loadOverview(),
    loadSalesFunnel(),
    loadMarketing(),
    loadRenewals(),
    loadFollowups(),
    loadRevenueAtRisk()
  ]);
}

// ── DATE CONTROLS BINDING (FLATPICKR RANGE POPUP) ────────────────────────────
const quickFilterSelect = document.getElementById('quickFilter');

const datePickerInstance = flatpickr('#dateRangePicker', {
  mode: 'range',
  dateFormat: 'Y-m-d',
  onClose: function(selectedDates) {
    if (selectedDates.length === 2) {
      const start = selectedDates[0];
      const end = selectedDates[1];
      
      const formatLocalDate = d => {
        const y = d.getFullYear();
        const m = String(d.getMonth() + 1).padStart(2, '0');
        const r = String(d.getDate()).padStart(2, '0');
        return `${y}-${m}-${r}`;
      };
      
      activeStartDate = formatLocalDate(start);
      activeEndDate = formatLocalDate(end);
      activeQuickFilter = '';
      quickFilterSelect.value = '';
      reloadAll();
    }
  }
});

quickFilterSelect.addEventListener('change', () => {
  activeQuickFilter = quickFilterSelect.value;
  activeStartDate = '';
  activeEndDate = '';
  datePickerInstance.clear();
  reloadAll();
});

// ── INIT ─────────────────────────────────────────────────────────────────────
(async()=>{
  await reloadAll();
})();
