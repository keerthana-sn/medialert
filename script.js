const themeToggle=document.getElementById('themeToggle');const saved=localStorage.getItem('theme')||'light';document.body.dataset.theme=saved;if(themeToggle)themeToggle.onclick=()=>{document.body.dataset.theme=document.body.dataset.theme==='dark'?'light':'dark';localStorage.setItem('theme',document.body.dataset.theme);};
const nb=document.getElementById('notifyBtn'),np=document.getElementById('notifyPanel');if(nb)nb.onclick=()=>np.classList.toggle('show');
document.querySelectorAll('.eye').forEach(b=>b.onclick=()=>{let i=b.previousElementSibling;i.type=i.type==='password'?'text':'password';b.innerHTML=i.type==='password'?'<i class="fa fa-eye"></i>':'<i class="fa fa-eye-slash"></i>';});
function toggleFeature(el){document.querySelectorAll('.smartFeature').forEach(x=>{if(x!==el)x.classList.remove('active')});el.classList.toggle('active')}
let search=document.getElementById('tableSearch');if(search)search.oninput=()=>{let q=search.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(r=>r.style.display=r.innerText.toLowerCase().includes(q)?'':'none');};
function listBox(id,obj){let box=document.getElementById(id);if(!box)return;box.innerHTML=Object.entries(obj||{}).map(([k,v])=>`<div class="miniItem"><b>${k}</b><br><small>${Array.isArray(v)?v.join(', '):v}</small></div>`).join('')}
async function loadCharts(){let r=await fetch('/api/chart-data');let d=await r.json();let color=getComputedStyle(document.body).color;let grid=document.body.dataset.theme==='light'?'rgba(16,32,51,.10)':'rgba(125,255,220,.12)';let common={responsive:true,maintainAspectRatio:true,plugins:{legend:{labels:{color}},tooltip:{backgroundColor:'rgba(10,18,32,.95)',padding:12,callbacks:{afterLabel:function(ctx){let label=ctx.label;let extra=[];if(d.category_medicines&&d.category_medicines[label])extra=['Medicines:',...d.category_medicines[label]];if(d.status_medicines&&d.status_medicines[label])extra=['Medicines:',...d.status_medicines[label]];if(d.month_medicines&&d.month_medicines[label])extra=['Medicines:',...d.month_medicines[label]];return extra;}}}},scales:{x:{ticks:{color,maxRotation:30,minRotation:0},grid:{color:grid}},y:{ticks:{color},grid:{color:grid},beginAtZero:true}}};
let mq=document.getElementById('medicineQtyChart');if(mq)new Chart(mq,{type:'bar',data:{labels:Object.keys(d.medicine_qty),datasets:[{label:'Medicine quantity',data:Object.values(d.medicine_qty),borderRadius:12}]},options:{...common,plugins:{...common.plugins,tooltip:{...common.plugins.tooltip,callbacks:{afterLabel:function(ctx){let m=ctx.label;return d.medicine_details&&d.medicine_details[m]?[`Category: ${d.medicine_details[m].category}`,`Supplier: ${d.medicine_details[m].supplier}`,`Status: ${d.medicine_details[m].status}`]:''}}}}}});
let mon=document.getElementById('monthsChart');if(mon)new Chart(mon,{type:'line',data:{labels:Object.keys(d.months),datasets:[{label:'Expiring medicines',data:Object.values(d.months),tension:.4,fill:true,pointRadius:5}]},options:common});
let cat=document.getElementById('catChart');if(cat)new Chart(cat,{type:'bar',data:{labels:Object.keys(d.categories),datasets:[{label:'Medicine count',data:Object.values(d.categories),borderRadius:12}]},options:common});
let st=document.getElementById('statusChart');if(st)new Chart(st,{type:'doughnut',data:{labels:Object.keys(d.statuses),datasets:[{data:Object.values(d.statuses),borderWidth:2}]},options:{responsive:true,plugins:{legend:{labels:{color}},tooltip:{callbacks:{afterLabel:function(ctx){let label=ctx.label;return d.status_medicines&&d.status_medicines[label]?['Medicines:',...d.status_medicines[label]]:''}}}}}});
listBox('catMedicineList',d.category_medicines);listBox('statusMedicineList',d.status_medicines);listBox('monthMedicineList',d.month_medicines);
}
function showFeature(index, btn){
  const data=window.featureData||[]; const f=data[index]; if(!f)return;
  document.querySelectorAll('.featureTab').forEach(x=>x.classList.remove('active')); btn.classList.add('active');
  const icon=document.getElementById('previewIcon'), title=document.getElementById('previewTitle'), text=document.getElementById('previewText'), long=document.getElementById('previewLong');
  if(icon) icon.className='fa '+f[0]; if(title) title.textContent=f[1]; if(text) text.textContent=f[2]; if(long) long.textContent=f[3];
}


// Improved feature change feedback without color-theme buttons
window.showFeature=function(index, btn){
  const data=window.featureData||[]; const f=data[index]; if(!f)return;
  document.querySelectorAll('.featureTab').forEach(x=>x.classList.remove('active')); btn.classList.add('active');
  const preview=document.getElementById('featurePreview');
  if(preview){ preview.className='featurePreview glass featureMood '+(f[4]||'danger')+' pop'; setTimeout(()=>preview.classList.remove('pop'),300); }
  const icon=document.getElementById('previewIcon'), title=document.getElementById('previewTitle'), text=document.getElementById('previewText'), long=document.getElementById('previewLong'), sample=document.getElementById('sampleOutput'), num=document.getElementById('featureNumber'), status=document.getElementById('previewStatus');
  if(icon) icon.className='fa '+f[0]; if(title) title.textContent=f[1]; if(text) text.textContent=f[2]; if(long) long.textContent=f[3]; if(sample) sample.textContent=f[5]||f[2]; if(num) num.textContent=String(index+1).padStart(2,'0'); if(status) status.textContent='Changed to '+f[1];
  document.querySelectorAll('#previewDots span').forEach((d,i)=>d.classList.toggle('on',i===index));
};
