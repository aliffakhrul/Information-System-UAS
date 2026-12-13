"use strict";
const target=document.getElementById('ml-comparison');
const source=document.getElementById('ml-chart-data');
if(target && source && window.Chart){
 const data=JSON.parse(source.textContent);
 new Chart(target,{type:'bar',data:{labels:data.map(x=>x.label),datasets:[{label:'Accuracy testing',data:data.map(x=>x.accuracy),backgroundColor:'#047857'},{label:'Macro F1 testing',data:data.map(x=>x.f1),backgroundColor:'#64748b'}]},options:{responsive:true,scales:{y:{min:0,max:1}}}});
}
