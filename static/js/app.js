function chartLine(id, labels, data){
  const el=document.getElementById(id); if(!el) return;
  new Chart(el,{type:'line',data:{labels,datasets:[{data,tension:.38,fill:true,borderWidth:3,pointRadius:4}]},options:{responsive:true,plugins:{legend:{display:false}},scales:{x:{grid:{color:'rgba(255,255,255,.05)'},ticks:{color:'#9da0aa'}},y:{grid:{color:'rgba(255,255,255,.06)'},ticks:{color:'#9da0aa',precision:0},beginAtZero:true}}}});
}
function chartAlunos(){
  const el=document.getElementById('alunosChart'); if(!el) return;
  const labels=JSON.parse(el.dataset.labels||'[]');
  const ativos=JSON.parse(el.dataset.ativos||'[]');
  const entradas=JSON.parse(el.dataset.entradas||'[]');
  const saidas=JSON.parse(el.dataset.saidas||'[]');
  new Chart(el,{type:'line',data:{labels,datasets:[
    {label:'Alunos ativos',data:ativos,tension:.35,borderWidth:3,pointRadius:4},
    {label:'Entradas',data:entradas,tension:.35,borderWidth:2,pointRadius:3},
    {label:'Saídas',data:saidas,tension:.35,borderWidth:2,pointRadius:3}
  ]},options:{responsive:true,plugins:{legend:{position:'bottom',labels:{color:'#f7f7f8'}}},scales:{x:{grid:{color:'rgba(255,255,255,.05)'},ticks:{color:'#9da0aa'}},y:{beginAtZero:true,grid:{color:'rgba(255,255,255,.06)'},ticks:{color:'#9da0aa',precision:0}}}}});
}
function chartDoughnut(id){
  const el=document.getElementById(id); if(!el) return;
  const recebido=Number(el.dataset.recebido||0), pendente=Number(el.dataset.pendente||0);
  new Chart(el,{type:'doughnut',data:{labels:['Recebido','Pendente'],datasets:[{data:[recebido,pendente],borderWidth:0}]},options:{plugins:{legend:{position:'bottom',labels:{color:'#f7f7f8'}},tooltip:{callbacks:{label:(ctx)=>`${ctx.label}: R$ ${Number(ctx.raw).toFixed(2).replace('.',',')}`}}},cutout:'72%'}});
}
function toastDemo(titulo){Swal.fire({title:titulo,text:'Ação demonstrativa executada com sucesso.',icon:'success',background:'#111216',color:'#fff',confirmButtonColor:'#ef1f25'});}
window.addEventListener('load',()=>{
 chartAlunos();
 chartDoughnut('receitaChart');
 chartLine('pesoChart',['15/04','15/05','15/06','15/07'],[67.5,66.2,65.1,64.8]);
 chartLine('mobilePesoChart',['S','T','Q','Q','S','S','D'],[68,67,67.5,66.8,66.2,65.8,66.4]);
 chartLine('evolucaoFullChart',['15/04','15/05','15/06','15/07'],[67.5,66.2,65.1,64.8]);
 const alunoSelect=document.getElementById('aluno_id');
 const alunoEnvio=document.getElementById('aluno_envio');
 if(alunoSelect&&alunoEnvio){alunoSelect.addEventListener('change',()=>alunoEnvio.value=alunoSelect.value);}
 document.querySelectorAll('form.confirm-action').forEach(form=>{
   form.addEventListener('submit',event=>{
     if(form.dataset.confirmed==='1') return;
     event.preventDefault();
     Swal.fire({title:form.dataset.confirmTitle||'Confirmar ação?',text:form.dataset.confirmText||'Esta ação não poderá ser desfeita.',icon:'warning',showCancelButton:true,confirmButtonText:'Sim, confirmar',cancelButtonText:'Cancelar',background:'#111216',color:'#fff',confirmButtonColor:'#ef1f25'}).then(result=>{if(result.isConfirmed){form.dataset.confirmed='1';form.requestSubmit();}});
   });
 });
});

// V2.5 — fecha mensagens em até 3 segundos e protege edições não salvas.
window.addEventListener('load',()=>{
  document.querySelectorAll('.auto-dismiss-alert').forEach(alertEl=>{
    window.setTimeout(()=>{
      if(!document.body.contains(alertEl)) return;
      if(window.bootstrap && bootstrap.Alert){
        bootstrap.Alert.getOrCreateInstance(alertEl).close();
      }else{
        alertEl.remove();
      }
    },3000);
  });

  const trackedForms=[...document.querySelectorAll('form[data-dirty-track="true"]')];
  const dirtyForms=()=>trackedForms.filter(form=>form.dataset.isDirty==='true');
  trackedForms.forEach(form=>{
    form.dataset.isDirty='false';
    form.addEventListener('input',()=>{form.dataset.isDirty='true';});
    form.addEventListener('change',()=>{form.dataset.isDirty='true';});
  });

  const warnUnsaved=()=>Swal.fire({
    title:'Alterações não salvas',
    text:'Você realizou uma edição. Salve as alterações antes de sair desta tela ou executar outra ação.',
    icon:'warning',
    confirmButtonText:'Entendi',
    background:'#111216',
    color:'#fff',
    confirmButtonColor:'#ef1f25'
  });

  window.addEventListener('beforeunload',event=>{
    if(!dirtyForms().length) return;
    event.preventDefault();
    event.returnValue='';
  });

  document.addEventListener('submit',event=>{
    const form=event.target;
    const dirty=dirtyForms();
    if(!dirty.length) return;
    const isTracked=form.matches('form[data-dirty-track="true"]');
    const otherDirty=dirty.filter(item=>item!==form);
    if((isTracked && otherDirty.length) || !isTracked){
      event.preventDefault();
      event.stopImmediatePropagation();
      warnUnsaved();
      return;
    }
    if(isTracked){form.dataset.isDirty='false';}
  },true);

  document.addEventListener('click',event=>{
    const link=event.target.closest('a[href]');
    if(!link || !dirtyForms().length) return;
    if(link.getAttribute('href').startsWith('#')) return;
    event.preventDefault();
    warnUnsaved();
  },true);
});
