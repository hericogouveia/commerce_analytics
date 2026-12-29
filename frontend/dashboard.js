'use strict';

const $ = (id) => document.getElementById(id);
const views = {
  executivo: ['Visão executiva', 'Desempenho comercial, caixa e posição de recebíveis.'],
  comercial: ['Comercial', 'Vendas, rentabilidade, mercados e desempenho de produtos.'],
  financeiro: ['Financeiro', 'Recebimentos, estornos e movimentações de caixa.'],
  recebiveis: ['Recebíveis', 'Posição de cobrança, inadimplência e faixas de atraso.'],
  qualidade: ['Qualidade de dados', 'Validação do pipeline dbt e rastreabilidade dos lotes.']
};
const state = {
  view: 'executivo', country: '', store: '', currency: '',
  salesFrom: '', salesTo: '', productFrom: '', productTo: '',
  cashFrom: '', cashTo: '', cashPeriod: 'month', method: '', cashAsOf: '',
  asOf: '', receivablesFrom: '', stores: [], currencies: [], cashMethods: [], referenceDates: [], cashReferences: [],
  salesDates: {}, cashDates: {}, ready: false
};
const colors = {navy:'#0B3C6F',blue:'#005C99',teal:'#147D81',good:'#17735C',bad:'#B0563B',amber:'#BB8422',gray:'#7B91A5'};
const agingLabels = {settled:'Quitadas',not_due:'A vencer',due_today:'Vence hoje','01-30':'1–30 dias','31-60':'31–60 dias','61-90':'61–90 dias','91+':'Mais de 90 dias'};
const agingColors = {settled:'#17735C',not_due:'#7B91A5',due_today:'#BB8422','01-30':'#D4A44D','31-60':'#CE8A46','61-90':'#CF7350','91+':'#B0563B'};
const settlementLabels = {paid:'Quitada',unpaid:'Não paga',partially_paid:'Parcialmente paga',overpaid:'Pagamento excedente'};
const methodLabels = {credit_card:'Cartão de crédito',debit_card:'Cartão de débito',bank_transfer:'Transferência bancária'};
const testLabels = {not_null:'Campos obrigatórios',unique:'Unicidade simples',unique_combination:'Unicidade composta',relationships:'Integridade referencial',relationships_combination:'Relacionamentos compostos',accepted_values:'Domínios aceitos',aggregate_reconciliation:'Reconciliação de agregações',singular:'Testes SQL específicos'};
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n = (value) => value === null || value === '' || value === undefined || !Number.isFinite(Number(value)) ? null : Number(value);
const numberFormat = new Intl.NumberFormat('pt-BR',{maximumFractionDigits:0});
const moneyFormat = new Intl.NumberFormat('pt-BR',{style:'currency',currency:'USD',minimumFractionDigits:2,maximumFractionDigits:2});
const int = (v) => n(v)===null ? '—' : numberFormat.format(Number(v));
const money = (v) => n(v)===null ? '—' : moneyFormat.format(Number(v));
const pct = (v) => n(v)===null ? '—' : Number(v).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})+'%';
const compact = (v, prefix='US$ ') => {
  const x = n(v);
  if (x===null) return '—';
  const a = Math.abs(x);
  const [div, label] = a >= 1e9 ? [1e9,' bi'] : a >= 1e6 ? [1e6,' mi'] : a >= 1e3 ? [1e3,' mil'] : [1,''];
  return (x<0?'−':'') + prefix + (a/div).toLocaleString('pt-BR',{maximumFractionDigits:2}) + label;
};
function dateLabel(v) {
  if(!v) return '—';
  const d = new Date(String(v).slice(0,10)+'T00:00:00Z');
  return Number.isNaN(d.getTime()) ? String(v) : d.toLocaleDateString('pt-BR',{timeZone:'UTC'});
}
function monthLabel(v) {
  if(!v) return '—';
  const d = new Date(String(v).slice(0,10)+'T00:00:00Z');
  return Number.isNaN(d.getTime()) ? String(v) : d.toLocaleDateString('pt-BR',{month:'short',year:'2-digit',timeZone:'UTC'}).replace('.','');
}
function timestampLabel(v) {
  if(!v) return '—';
  const d = new Date(v);
  return Number.isNaN(d.getTime()) ? String(v) : d.toLocaleString('pt-BR');
}
const countryLabel = (row) => row.country_code==='--' || row.country_name==='Online' ? 'Online (canal)' : row.country_name ?? row.country_code ?? 'Não informado';
const rangeLabel = (a,b) => a && b ? dateLabel(a)+' a '+dateLabel(b) : a ? 'A partir de '+dateLabel(a) : b ? 'Até '+dateLabel(b) : 'Todos os períodos disponíveis';
function percentage(a,b){return n(a)!==null && n(b)>0 ? 100*Number(a)/Number(b) : null;}

async function api(path, params={}, signal) {
  const search = new URLSearchParams();
  for (const [key,value] of Object.entries(params)) if(value !== '' && value !== null && value !== undefined) search.set(key, String(value));
  const url = path + (search.size ? '?'+search : '');
  const response = await fetch(url, {signal,headers:{Accept:'application/json'},cache:'no-store'});
  if (!response.ok) {
    let detail = '';
    try { const e=await response.json(); if(typeof e.detail==='string') detail=' — '+e.detail; } catch {}
    throw new Error('API '+response.status+detail);
  }
  return response.json();
}
function baseParams(){return {country_code:state.country,store_key:state.store,currency_code:state.currency};}
function salesParams(){return {...baseParams(),date_from:state.salesFrom,date_to:state.salesTo};}
function productParams(){return {...baseParams(),month_from:state.productFrom?state.productFrom+'-01':'',month_to:state.productTo?state.productTo+'-01':'',limit:15};}
function cashParams(){return {...baseParams(),date_from:state.cashFrom,date_to:state.cashTo,payment_method:state.method,as_of_date:state.cashAsOf};}
function receivableParams(){return {...baseParams(),as_of_date:state.asOf};}
function option(value,label,selected){return '<option value="'+esc(value)+'"'+(String(value)===String(selected)?' selected':'')+'>'+esc(label)+'</option>';}
function fillGlobal() {
  const countries = new Map();
  for(const row of state.stores) countries.set(row.country_code,countryLabel(row));
  const countryChoices = [...countries.entries()].sort((a,b)=>a[1].localeCompare(b[1],'pt-BR'));
  $('country').innerHTML = option('','Todos',state.country)+countryChoices.map(([key,name])=>option(key,name,state.country)).join('');
  const stores = state.stores.filter(r=>!state.country || r.country_code===state.country);
  if(state.store&&!stores.some(r=>String(r.store_key)===state.store)) state.store='';
  $('store').innerHTML = option('','Todas',state.store)+stores.map(r=>option(r.store_key,r.store_description||('Loja '+r.store_key),state.store)).join('');
  $('currency').innerHTML = option('','Todas',state.currency)+state.currencies.map(v=>option(v,v,state.currency)).join('');
}
function inputField(label,id,type,value,min='',max=''){
  return '<div class="filter-field"><label for="'+esc(id)+'">'+esc(label)+'</label><input id="'+esc(id)+'" type="'+esc(type)+'" value="'+esc(value)+'"'+(min?' min="'+esc(min)+'"':'')+(max?' max="'+esc(max)+'"':'')+'></div>';
}
function selectField(label,id,values,selected){
  return '<div class="filter-field"><label for="'+esc(id)+'">'+esc(label)+'</label><select id="'+esc(id)+'">'+values.map(([k,v])=>option(k,v,selected)).join('')+'</select></div>';
}
function renderControls() {
  const box = $('context-controls');
  $('global-filters').classList.toggle('hidden',state.view==='qualidade');
  if(state.view==='comercial') {
    box.innerHTML = inputField('Data do pedido · início','salesFrom','date',state.salesFrom,state.salesDates.min_date,state.salesDates.max_date)+inputField('Data do pedido · fim','salesTo','date',state.salesTo,state.salesDates.min_date,state.salesDates.max_date);
  } else if(state.view==='financeiro') {
    box.innerHTML = inputField('Movimentação · início','cashFrom','date',state.cashFrom,state.cashDates.min_date,state.cashDates.max_date)+inputField('Movimentação · fim','cashTo','date',state.cashTo,state.cashDates.min_date,state.cashDates.max_date)
    +selectField('Meio de pagamento','method',[['','Todos'],...state.cashMethods.map(k=>[k,methodLabels[k]||k])],state.method)
    +selectField('Referência do lote','cashAsOf',[['','Todas'],...state.cashReferences.map(v=>[v,dateLabel(v)])],state.cashAsOf)
    +selectField('Periodicidade','cashPeriod',[['month','Mensal'],['day','Diária']],state.cashPeriod);
  } else if(state.view==='recebiveis') {
    const lastDate=state.asOf||state.referenceDates[0]||'';
    const historyDates=state.referenceDates.filter(v=>!lastDate||v<=lastDate);
    if(state.receivablesFrom&&!historyDates.includes(state.receivablesFrom)) state.receivablesFrom='';
    box.innerHTML = selectField('Posição de recebíveis em','asOf',[['','Mais recente'],...state.referenceDates.map(v=>[v,dateLabel(v)])],state.asOf)
      +selectField('Histórico a partir de','receivablesFrom',[['','Início da série'],...historyDates.slice().reverse().map(v=>[v,monthLabel(v)])],state.receivablesFrom);
  } else {
    box.innerHTML = '';
  }
  box.querySelectorAll('input,select').forEach(el=>el.addEventListener('change',()=>{
    state[el.id]=el.value;
    if(el.id==='asOf'&&state.view==='recebiveis') renderControls();
    loadView();
  }));
}
function scopeNote(html){$('scope-note').innerHTML=html;}
function kpi(label,value,detail='',tone=''){
  return '<article class="kpi '+esc(tone)+'"><div class="label">'+esc(label)+'</div><div class="value">'+esc(value)+'</div><div class="detail">'+esc(detail)+'</div></article>';
}
function kpis(items){return '<section class="kpi-grid" aria-label="Indicadores">'+items.join('')+'</section>';}
function panel(title,description,html,full=false) {
  return '<article class="panel'+(full?' full':'')+'"><div class="panel-head"><div><h2>'+esc(title)+'</h2>'+(description?'<p class="description">'+esc(description)+'</p>':'')+'</div></div>'+html+'</article>';
}
function grid(a,b,equal=false){return '<section class="panel-grid'+(equal?' equal':'')+'">'+a+b+'</section>';}
function empty(message='Nenhum dado para os filtros selecionados.'){return '<div class="empty">'+esc(message)+'</div>';}
function metricLine(label,value,detail='',className=''){
  return '<div class="metric-line"><span>'+esc(label)+(detail?'<small>'+esc(detail)+'</small>':'')+'</span><strong class="'+esc(className)+'">'+esc(value)+'</strong></div>';
}
function bars(rows,{label,value,format=money,color=()=>colors.blue}={}){
  if(!rows.length) return empty();
  const max=Math.max(0,...rows.map(r=>Math.abs(Number(value(r))||0)));
  return '<div class="bar-list">'+rows.map(r=>{
    const x=Number(value(r))||0, w=max?Math.abs(x)/max*100:0;
    return '<div class="bar-row"><div class="bar-meta"><span class="bar-name" title="'+esc(label(r))+'">'+esc(label(r))+'</span><strong>'+esc(format(x))+'</strong></div><div class="bar-track"><div class="bar-fill" style="width:'+w.toFixed(3)+'%;background:'+esc(color(r))+'"></div></div></div>';
  }).join('')+'</div>';
}
function table(rows,columns){
  if(!rows.length) return empty();
  return '<div class="table-wrap"><table><thead><tr>'+columns.map(c=>'<th scope="col" class="'+(c.num?'num':'')+'">'+esc(c.label)+'</th>').join('')+'</tr></thead><tbody>'+
  rows.map(r=>'<tr>'+columns.map(c=>'<td class="'+(c.num?'num':'')+(c.wrap?' wrap':'')+'">'+(c.html?c.html(r):esc((c.format||((x)=>x))(c.value?c.value(r):r[c.key])??'—'))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
const tCol=(label,key,format=(v)=>v,opts={})=>({label,key,format,...opts});
const statusPill=(ok)=>'<span class="status-pill'+(ok?'':' fail')+'">'+(ok?'Validado':'Verificar')+'</span>';

function chart(rows, label, series, type='bar', options={}) {
  if(!rows.length) return empty();
  const W=620,H=245,L=65,R=15,T=12,B=38,PW=W-L-R,PH=H-T-B;
  const axisFormat=options.axisFormat||((v)=>compact(v,'').trim());
  const valueFormat=options.valueFormat||money;
  const values=rows.flatMap(r=>series.map(s=>n(r[s.key]))).filter(v=>v!==null);
  if(!values.length) return empty('Indicador indisponível neste período.');
  const max=Math.max(0,options.yMax||0,...values), min=Math.min(0,...values);
  const rawSpan=max-min||1;
  const base=Math.pow(10,Math.floor(Math.log10(rawSpan/4)));
  const step=[1,2,2.5,5,10].map(x=>x*base).find(x=>x>=rawSpan/4)||base*10;
  const hi=Math.ceil(max/step)*step||step, lo=Math.floor(min/step)*step;
  const scale=hi-lo||1;
  const y=(v)=>T+PH-(v-lo)/scale*PH;
  const x=(i)=>L+(i+.5)*PW/rows.length;
  let draw='<svg class="chart" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(series.map(s=>s.label).join(', '))+'">';
  for(let v=lo,k=0;v<=hi+step/100&&k<12;v+=step,k++){
    const yy=y(v);
    draw+='<line class="grid" x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'"/><text class="axis-label" text-anchor="end" x="'+(L-7)+'" y="'+(yy+3)+'">'+esc(axisFormat(v))+'</text>';
  }
  const labelEvery=Math.max(1,Math.ceil(rows.length/7));
  for(let i=0;i<rows.length;i++) if(i%labelEvery===0||i===rows.length-1){
    if(i===rows.length-1&&i%labelEvery!==0&&i-(Math.floor(i/labelEvery)*labelEvery)<labelEvery/2) continue;
    draw+='<text class="axis-label" text-anchor="middle" x="'+x(i)+'" y="'+(H-12)+'">'+esc(label(rows[i]))+'</text>';
  }
  for(let j=0;j<series.length;j++){
    const s=series[j];
    if(type==='line'){
      // Missing ratios must not be represented as zero or connected across gaps.
      let segments=[[]];
      rows.forEach((r,i)=>{
        const val=n(r[s.key]);
        if(val===null){
          if(segments[segments.length-1].length) segments.push([]);
        }else{
          segments[segments.length-1].push(x(i)+','+y(val));
        }
      });
      segments.filter(points=>points.length>1).forEach(points=>{
        draw+='<polyline points="'+points.join(' ')+'" fill="none" stroke="'+s.color+'" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>';
      });
      rows.forEach((r,i)=>{
        const val=n(r[s.key]);
        if(val===null)return;
        draw+='<circle cx="'+x(i)+'" cy="'+y(val)+'" r="'+(rows.length>35?2:3.5)+'" fill="'+s.color+'"><title>'+esc(label(r)+' · '+s.label+': '+valueFormat(val))+'</title></circle>';
      });
    }else{
      const group=Math.min(PW/rows.length*.7,64), width=Math.max(1,group/series.length-2);
      rows.forEach((r,i)=>{
        const val=n(r[s.key]);
        if(val===null)return;
        const yy=Math.min(y(val),y(0)), hh=Math.abs(y(val)-y(0));
        draw+='<rect x="'+(x(i)-group/2+j*group/series.length+1)+'" y="'+yy+'" width="'+width+'" height="'+hh+'" rx="2" fill="'+s.color+'"><title>'+esc(label(r)+' · '+s.label+': '+valueFormat(val))+'</title></rect>';
      });
    }
  }
  draw+='</svg>';
  return '<div class="chart-wrap">'+draw+'<div class="chart-legend">'+series.map(s=>'<span><i style="background:'+s.color+'"></i>'+esc(s.label)+'</span>').join('')+'</div></div>';
}

async function executive(signal){
  const base=baseParams();
  const [sales,cash,recv,monthlySales,monthlyCash,aging,quality] = await Promise.all([
    api('/api/comercial/indicadores',base,signal),
    api('/api/financeiro/indicadores',base,signal),
    api('/api/recebiveis/indicadores',base,signal),
    api('/api/comercial/evolucao',base,signal),
    api('/api/financeiro/evolucao',{...base,period:'month'},signal),
    api('/api/recebiveis/aging',base,signal),
    api('/api/qualidade/resumo',{},signal).catch(e=>{if(e.name==='AbortError') throw e;return null;})
  ]);
  const keyCards=kpis([
    kpi('Receita líquida',compact(sales.net_revenue_usd),int(sales.orders)+' pedidos · base comercial','accent'),
    kpi('Recebimentos líquidos',compact(cash.net_received_usd),int(cash.movements)+' movimentações · câmbio efetivo','good'),
    kpi('Saldo a receber',compact(recv.outstanding_usd),'Posição em '+dateLabel(recv.as_of_date),'accent'),
    kpi('Saldo inadimplente',compact(recv.overdue_usd),pct(recv.overdue_rate_pct)+' do saldo a receber','bad')
  ]);
  const charts=grid(
    panel('Evolução comercial','Receita e margem por mês do pedido.',chart(monthlySales,r=>monthLabel(r.month),[{key:'revenue_usd',label:'Receita líquida',color:colors.navy},{key:'margin_usd',label:'Margem bruta',color:colors.teal}])),
    panel('Fluxo de caixa','Recebimento líquido por mês da movimentação.',chart(monthlyCash,r=>monthLabel(r.period),[{key:'net_received_usd',label:'Recebimento líquido',color:colors.blue}],'line'))
  );
  const overdue=aging.filter(r=>Number(r.overdue_installments)>0);
  const bottom=grid(
    panel('Aging da inadimplência','Valores convertidos pelo câmbio da data de referência.',bars(overdue,{label:r=>agingLabels[r.aging_bucket]||r.aging_bucket,value:r=>r.overdue_usd,format:compact,color:r=>agingColors[r.aging_bucket]||colors.bad})),
    panel('Indicadores de controle','',metricLine('Margem bruta percentual',pct(sales.margin_pct))+
      metricLine('Ticket médio',money(sales.average_ticket_usd))+
      metricLine('Taxa de recebimento',pct(recv.collection_rate_pct),'Base cambial do pedido')+
      metricLine('Percentual de estornos',pct(cash.refund_rate_pct))+
      metricLine('Testes dbt aprovados',quality?int(quality.tests.passed)+' / '+int(quality.tests.total):'Indisponível',quality?.schema_version===2?'Validação consolidada':'Última execução completa',(quality?.validation_success??quality?.build_success)?'positive':''))
  );
  return {html:keyCards+charts+bottom, note:'<strong>Escopo:</strong> vendas '+esc(rangeLabel(state.salesDates.min_date,state.salesDates.max_date))+' · caixa '+esc(rangeLabel(state.cashDates.min_date,state.cashDates.max_date))+' · recebíveis em '+esc(dateLabel(recv.as_of_date))+'. Bases temporais distintas.'};
}
async function commercial(signal){
  const params=salesParams();
  const [summary,evolution,countries,products]=await Promise.all([
    api('/api/comercial/indicadores',params,signal),
    api('/api/comercial/evolucao',params,signal),
    api('/api/comercial/paises',params,signal),
    api('/api/comercial/produtos',productParams(),signal)
  ]);
  const cards=kpis([
    kpi('Receita líquida',compact(summary.net_revenue_usd),'Bruta: '+compact(summary.gross_revenue_usd),'accent'),
    kpi('Margem bruta',compact(summary.gross_margin_usd),pct(summary.margin_pct)+' da receita líquida','good'),
    kpi('Pedidos',int(summary.orders),int(summary.items)+' linhas de itens'),
    kpi('Ticket médio',money(summary.average_ticket_usd),int(summary.quantity)+' unidades vendidas')
  ]);
  const charts=grid(
    panel('Receita e margem','Evolução mensal no intervalo de pedidos selecionado.',chart(evolution,r=>monthLabel(r.month),[{key:'revenue_usd',label:'Receita líquida',color:colors.navy},{key:'margin_usd',label:'Margem bruta',color:colors.teal}])),
    panel('Receita por mercado e canal','Online é um canal, não um país.',bars(countries,{label:countryLabel,value:r=>r.revenue_usd,format:compact,color:r=>r.country_code==='--'?colors.gray:colors.blue}))
  );
  const productControls='<div class="panel-controls">'+inputField('Mês inicial','productFrom','month',state.productFrom,state.salesDates.min_date?.slice(0,7),state.salesDates.max_date?.slice(0,7))+inputField('Mês final','productTo','month',state.productTo,state.salesDates.min_date?.slice(0,7),state.salesDates.max_date?.slice(0,7))+'</div>';
  const productTable=table(products,[
    tCol('#','ranking',int,{num:true}),tCol('Produto','product_name',x=>x,{wrap:true}),tCol('Categoria','category_name'),
    tCol('Unidades','quantity',int,{num:true}),tCol('Receita (USD)','revenue_usd',money,{num:true}),tCol('Margem','margin_pct',pct,{num:true}),tCol('Pareto acumulado','cumulative_pct',pct,{num:true})
  ]);
  const pareto=products.length?'<p class="note">Os '+int(products.length)+' produtos exibidos representam '+esc(pct(products.at(-1).cumulative_pct))+' da receita dos produtos no recorte mensal. O denominador inclui todos os produtos filtrados.</p>':'';
  return {html:cards+charts+panel('Ranking de produtos','Produtos agrupados por mês completo; os filtros diários acima não se aplicam a este painel.',productControls+productTable+pareto,true),
    note:'<strong>Período de pedidos:</strong> '+esc(rangeLabel(state.salesFrom,state.salesTo))+' · Valores exibidos em USD.'};
}
async function financial(signal){
  const params=cashParams();
  const [summary,evolution,methods,currencies]=await Promise.all([
    api('/api/financeiro/indicadores',params,signal),
    api('/api/financeiro/evolucao',{...params,period:state.cashPeriod},signal),
    api('/api/financeiro/meios-pagamento',params,signal),
    api('/api/financeiro/moedas',params,signal)
  ]);
  const cards=kpis([
    kpi('Recebimentos líquidos',compact(summary.net_received_usd),int(summary.movements)+' movimentações','good'),
    kpi('Recebimentos brutos',compact(summary.received_usd),int(summary.receipts)+' recebimentos','accent'),
    kpi('Estornos',compact(summary.refunded_usd),int(summary.refunds)+' estornos · '+pct(summary.refund_rate_pct),'bad'),
    kpi('Diferença cambial',compact(summary.fx_difference_usd),'Base pagamento − base pedido',Number(summary.fx_difference_usd)<0?'bad':'good')
  ]);
  const charts=grid(
    panel('Movimentações ao longo do tempo','Recebimentos líquidos e brutos em USD.',chart(evolution,r=>state.cashPeriod==='day'?dateLabel(r.period).slice(0,5):monthLabel(r.period),[{key:'net_received_usd',label:'Recebimento líquido',color:colors.blue},{key:'received_usd',label:'Recebimento bruto',color:colors.teal}],'line')),
    panel(
    'Meios de pagamento',
    'Recebimentos líquidos por método.',
    bars(methods, {
        label: r => methodLabels[r.payment_method] || r.payment_method,
        value: r => r.net_received_usd,
        format: money,
        color: () => colors.blue
    })
)
  );
  const rows=table(currencies,[
    tCol('Moeda','currency_code'), tCol('Movimentações','movements',int,{num:true}),
    tCol('Valor local','net_received_local',v=>n(v)===null?'—':Number(v).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2}),{num:true}),
    tCol('USD · pedido','net_received_order_usd',money,{num:true}),tCol('USD · movimentação','net_received_usd',money,{num:true}),tCol('Diferença USD','fx_difference_usd',money,{num:true})
  ]);
  return {html:cards+charts+panel('Perspectivas cambiais','Os valores locais são apresentados por moeda e não devem ser somados entre si.',rows+'<p class="note">A diferença cambial é analítica, não um cálculo contábil formal de ganho ou perda cambial.</p>',true),
    note:'<strong>Período de movimentações:</strong> '+esc(rangeLabel(state.cashFrom,state.cashTo))+' · Câmbio da data da movimentação.'};
}
async function receivables(signal){
  const params=receivableParams();
  const reference=state.asOf||state.referenceDates[0]||'';
  const historyParams={...baseParams(),date_from:state.receivablesFrom,date_to:reference};
  const [summary,aging,situations,countries,evolution]=await Promise.all([
    api('/api/recebiveis/indicadores',params,signal),
    api('/api/recebiveis/aging',params,signal),
    api('/api/recebiveis/situacoes',params,signal),
    api('/api/recebiveis/paises',params,signal),
    api('/api/recebiveis/evolucao',historyParams,signal)
  ]);
  const cards=kpis([
    kpi('Saldo a receber',compact(summary.outstanding_usd),int(summary.outstanding_installments)+' parcelas em aberto','accent'),
    kpi('Saldo inadimplente',compact(summary.overdue_usd),int(summary.overdue_installments)+' parcelas vencidas','bad'),
    kpi('Inadimplência monetária',pct(summary.overdue_rate_pct),'Valor vencido / saldo a receber','bad'),
    kpi('Taxa de recebimento',pct(summary.collection_rate_pct),'Recebido / previsto · base pedido','good')
  ]);
  const history=grid(
    panel('Evolução da carteira','Saldos em USD avaliados no câmbio de cada fechamento.',chart(evolution,r=>monthLabel(r.period),[
      {key:'outstanding_usd',label:'Saldo a receber',color:colors.navy},
      {key:'overdue_usd',label:'Saldo vencido',color:colors.bad}
    ],'line')),
    panel('Evolução das taxas','Inadimplência: vencido / aberto. Recebimento: recebido / previsto no câmbio do pedido.',chart(evolution,r=>monthLabel(r.period),[
      {key:'overdue_rate_pct',label:'Inadimplência monetária',color:colors.bad},
      {key:'collection_rate_pct',label:'Recebimento acumulado',color:colors.good}
    ],'line',{axisFormat:v=>Number(v).toLocaleString('pt-BR',{maximumFractionDigits:1})+'%',valueFormat:pct,yMax:100}))
  );
  const historicAging=panel('Evolução do aging','Saldo vencido em USD por faixa de atraso; cada ponto é uma posição mensal.',chart(evolution,r=>monthLabel(r.period),[
    {key:'overdue_01_30_usd',label:'1–30 dias',color:agingColors['01-30']},
    {key:'overdue_31_60_usd',label:'31–60 dias',color:agingColors['31-60']},
    {key:'overdue_61_90_usd',label:'61–90 dias',color:agingColors['61-90']},
    {key:'overdue_91_plus_usd',label:'Mais de 90 dias',color:agingColors['91+']}
  ],'line'),true);
  const monthlyTable=table(evolution.slice(-12).reverse(),[
    tCol('Fechamento','period',dateLabel),tCol('Parcelas','installments',int,{num:true}),
    tCol('Saldo aberto','outstanding_usd',money,{num:true}),tCol('Saldo vencido','overdue_usd',money,{num:true}),
    tCol('Inadimplência','overdue_rate_pct',pct,{num:true}),tCol('Recebimento','collection_rate_pct',pct,{num:true})
  ]);
  const overdue=aging.filter(r=>Number(r.overdue_installments)>0);
  const first=grid(
    panel('Aging da inadimplência','Valor vencido por faixa de dias de atraso.',bars(overdue,{label:r=>agingLabels[r.aging_bucket]||r.aging_bucket,value:r=>r.overdue_usd,format:compact,color:r=>agingColors[r.aging_bucket]||colors.bad})),
    panel('Situação das parcelas','Distribuição quantitativa.',bars(situations,{label:r=>settlementLabels[r.settlement_status]||r.settlement_status,value:r=>r.installments,format:int,color:r=>r.settlement_status==='paid'?colors.good:r.settlement_status==='unpaid'?colors.gray:colors.amber})+metricLine('Total de parcelas',int(summary.installments))+metricLine('Inadimplência por quantidade',pct(summary.overdue_installment_pct),'Parcelas vencidas / todas as parcelas'))
  );
  const agingTable=table(aging,[
    {label:'Faixa',value:r=>agingLabels[r.aging_bucket]||r.aging_bucket},tCol('Parcelas','installments',int,{num:true}),tCol('Vencidas','overdue_installments',int,{num:true}),tCol('Saldo aberto','outstanding_usd',money,{num:true}),tCol('Saldo vencido','overdue_usd',money,{num:true})
  ]);
  const regionTable=table(countries,[
    {label:'Mercado / canal',value:countryLabel},tCol('Parcelas','installments',int,{num:true}),tCol('Vencidas','overdue_installments',int,{num:true}),tCol('Saldo aberto','outstanding_usd',money,{num:true}),tCol('Saldo vencido','overdue_usd',money,{num:true}),tCol('Inadimplência','overdue_rate_pct',pct,{num:true})
  ]);
  return {html:cards+history+historicAging+first+panel('Detalhamento do aging','Valores avaliados na data de referência.',agingTable,true)+panel('Inadimplência por mercado e canal','Percentual monetário de inadimplência por saldo aberto.',regionTable,true)+panel('Últimos 12 fechamentos do histórico selecionado','Posições individuais; não somar saldos entre meses.',monthlyTable,true),
    note:'<strong>Posição financeira:</strong> '+esc(dateLabel(summary.as_of_date||reference))+' · Histórico: '+esc(rangeLabel(state.receivablesFrom||state.referenceDates[state.referenceDates.length-1],reference))+' · Dados financeiros simulados.'};
}
async function quality(signal){
  const [summary,batches]=await Promise.all([api('/api/qualidade/resumo',{},signal),api('/api/qualidade/lotes',{},signal)]);
  const tests=summary.tests||{}, models=summary.models||{};
  const consolidated=summary.schema_version===2;
  const evidence=summary.evidence||{};
  const valid=consolidated?summary.validation_success:summary.build_success;
  const cards=kpis(consolidated?[
    kpi('Testes aprovados',int(tests.passed)+' / '+int(tests.total),pct(tests.pass_rate)+' de aprovação',valid?'good':'bad'),
    kpi('Modelos disponíveis',int(models.present)+' / '+int(models.total),int(models.materializations?.table||0)+' tabelas · '+int(models.materializations?.incremental||0)+' incrementais · '+int(models.materializations?.view||0)+' views','accent'),
    kpi('Recursos conferidos',int(summary.total_resources),'Testes aprovados e modelos presentes',valid?'good':'bad'),
    kpi('Execuções com evidências',int(evidence.executions),int(evidence.legacy_passed)+' reaproveitados · '+int(evidence.fresh_passed)+' novos')
  ]:[
    kpi('Testes aprovados',int(tests.passed)+' / '+int(tests.total),pct(tests.pass_rate)+' de aprovação',valid?'good':'bad'),
    kpi('Modelos dbt',int(models.total),int(models.materializations?.table||0)+' tabelas · '+int(models.materializations?.view||0)+' views','accent'),
    kpi('Operações',int(summary.total_operations),valid?'Execução concluída com sucesso':'Verificar execução',valid?'good':'bad'),
    kpi('Tempo de build',n(summary.execution_seconds)===null?'—':Number(summary.execution_seconds).toLocaleString('pt-BR')+' s','dbt '+(summary.dbt_version||'—'))
  ]);
  const types=Object.entries(tests.by_type||{}).map(([type,status])=>({type,count:Object.values(status).reduce((a,b)=>a+Number(b),0),passed:status.pass||0})).sort((a,b)=>b.count-a.count);
  const details=[...(summary.model_details||[])];
  const durations=details.slice().sort((a,b)=>Number(b.execution_seconds)-Number(a.execution_seconds));
  const batchTable=table(batches,[
    tCol('Lote','batch_number',int),tCol('Referência','as_of_date',dateLabel),
    tCol('Pedidos esperados','expected_orders',int,{num:true}),tCol('Pedidos reais','actual_orders',int,{num:true}),
    tCol('Parcelas esperadas','expected_installments',int,{num:true}),tCol('Parcelas reais','actual_installments',int,{num:true}),
    tCol('Movimentações esperadas','expected_payments',int,{num:true}),tCol('Movimentações reais','actual_payments',int,{num:true}),
    {label:'Reconciliação',html:r=>statusPill(r.reconciled===true)}
  ]);
  const detail=consolidated?table(details,[
    tCol('Modelo','name'),tCol('Schema','schema'),tCol('Materialização','materialization'),
    {label:'Relação no banco',html:r=>r.status==='present'?'<span class="status-pill ok">Disponível</span>':statusPill(false)}
  ]):table(durations,[tCol('Modelo','name'),tCol('Materialização','materialization'),{label:'Status',html:r=>statusPill(r.status==='success')},tCol('Tempo (s)','execution_seconds',v=>n(v)===null?'—':Number(v).toLocaleString('pt-BR',{maximumFractionDigits:3}),{num:true})]);
  const provenance=[
    {label:'Aprovações anteriores',count:evidence.legacy_passed||0,color:colors.gray},
    {label:'Novas aprovações',count:evidence.fresh_passed||0,color:colors.good}
  ];
  const top=grid(
    panel('Testes por tipo',consolidated?'Último status de cada teste da campanha.':'Resultados da última execução completa.',bars(types,{label:r=>testLabels[r.type]||r.type,value:r=>r.count,format:int,color:r=>r.passed===r.count?colors.blue:colors.bad})),
    consolidated?panel('Origem das evidências','Testes distintos, sem contar novamente as reexecuções.',bars(provenance,{label:r=>r.label,value:r=>r.count,format:int,color:r=>r.color})+
      metricLine('Manifesto histórico pareado',evidence.legacy_passed?'Não preservado':'Não aplicável',evidence.legacy_passed?'Reuso por identificador e status; pressupõe definições e dados inalterados.':'')+
      metricLine('Build completo','Não executado','Relações verificadas no catálogo do banco.')):
    panel('Modelos mais demorados','Tempo individual; a execução foi concorrente.',bars(durations.slice(0,7),{label:r=>r.name,value:r=>r.execution_seconds,format:v=>Number(v).toLocaleString('pt-BR',{maximumFractionDigits:2})+' s'}))
  );
  const evidenceTable=consolidated?panel('Execuções utilizadas','Aprovações únicas atribuídas à última evidência de cada teste.',table(evidence.runs||[],[
    tCol('Execução','generated_at',timestampLabel),
    tCol('Origem','kind',v=>v==='legacy_id_match'?'Evidência anterior':'Manifesto pareado'),
    tCol('Testes aprovados','approved_tests',int,{num:true})
  ]),true):'';
  return {html:cards+top+panel('Controle dos lotes financeiros',consolidated?'Reconciliação das fatos na data da exportação.':'Comparação dos volumes de ingestão com as tabelas fato.',batchTable,true)+panel('Detalhamento dos modelos',consolidated?'Disponibilidade e materialização verificadas no catálogo.':'Resultados registrados pelo dbt.',detail,true)+evidenceTable,
    note:consolidated?'<strong>Validação consolidada exportada:</strong> '+esc(timestampLabel(summary.generated_at))+' · Lotes verificados em '+esc(timestampLabel(summary.batches?.checked_at))+' · Nenhum build integral nesta campanha.':'<strong>Último build completo exportado:</strong> '+esc(timestampLabel(summary.generated_at))+' · A verificação de lotes consulta o banco atual.'};
  }
const loaders={executivo:executive,comercial:commercial,financeiro:financial,recebiveis:receivables,qualidade:quality};

let controller = null;
let sequence=0;
async function loadView() {
  if(!state.ready){return initialize();}
  if(controller) controller.abort();
  controller=new AbortController();const signal=controller.signal, current=++sequence;
  $('content').setAttribute('aria-busy','true');$('refresh').disabled=true;
  scopeNote('');
  $('content').innerHTML='<div class="loading"><span class="spinner"></span>Consultando dados…</div>';
  try {
    if((state.view==='comercial'&&((state.salesFrom&&state.salesTo&&state.salesFrom>state.salesTo)||(state.productFrom&&state.productTo&&state.productFrom>state.productTo)))||(state.view==='financeiro'&&state.cashFrom&&state.cashTo&&state.cashFrom>state.cashTo)) throw new Error('A data inicial deve ser anterior ou igual à final.');
    const view=state.view, result=await loaders[view](signal);
    if(current!==sequence)return;
    $('content').innerHTML=result.html;
    scopeNote(result.note);
    for(const id of ['productFrom','productTo']) {
      const el=$(id);
      if(el)el.addEventListener('change',()=>{
        const from=id==='productFrom'?el.value:state.productFrom;
        const to=id==='productTo'?el.value:state.productTo;
        if((from&&to&&from>to)||!el.validity.valid){
          el.value=state[id];
          el.setCustomValidity('Selecione um mês válido. O mês inicial não pode ser posterior ao final.');
          el.reportValidity();
          el.setCustomValidity('');
          return;
        }
        state[id]=el.value;
        loadView();
      });
    }
  } catch(error){
    if(error.name==='AbortError'||current!==sequence)return;
    $('content').innerHTML='<div class="error"><strong>Não foi possível carregar os dados</strong>'+esc(error.message)+'<br><button class="button secondary" id="retry">Tentar novamente</button></div>';
    $('retry').addEventListener('click',loadView);
  } finally{
    if(current===sequence){$('content').setAttribute('aria-busy','false');$('refresh').disabled=false;}
  }
}
function activate(view) {
  state.view=views[view]?view:'executivo';
  $('page-title').textContent=views[state.view][0];$('page-subtitle').textContent=views[state.view][1];
  document.title=views[state.view][0]+' | Commerce Analytics';
  document.querySelectorAll('.nav-button').forEach(btn=>{
    const active=btn.dataset.view===state.view;btn.classList.toggle('active',active);
    if(active)btn.setAttribute('aria-current','page');else btn.removeAttribute('aria-current');
  });
  renderControls();if(state.ready)loadView();
}
let initialization=null;
function initialize(){
  if(initialization)return initialization;
  initialization=(async()=>{
    $('refresh').disabled=true;
    $('content').innerHTML='<div class="loading"><span class="spinner"></span>Conectando à API…</div>';
    try{
      const [health,commercial,cash,refs]=await Promise.all([
        api('/health'),api('/api/comercial/filtros'),api('/api/financeiro/filtros'),api('/api/recebiveis/filtros')
      ]);
      state.stores=commercial.stores||[];state.currencies=(commercial.currencies||[]).map(r=>r.currency_code);
      state.salesDates=commercial.dates||{}; state.salesFrom=state.salesDates.min_date||'';state.salesTo=state.salesDates.max_date||'';
      state.productFrom=state.salesFrom.slice(0,7);state.productTo=state.salesTo.slice(0,7);
      state.cashDates=cash.dates||{};state.cashFrom=state.cashDates.min_date||'';state.cashTo=state.cashDates.max_date||'';
      state.cashMethods=(cash.payment_methods||[]).map(r=>r.payment_method);
      state.cashReferences=(cash.as_of_dates||[]).map(r=>r.as_of_date);
      state.referenceDates=(refs||[]).map(r=>r.as_of_date);
      state.ready=true;
      $('connection-dot').className=health.status==='ok'?'ok':'fail';
      $('connection-text').textContent=health.status==='ok'?'API conectada':'Verificar API';
      fillGlobal();
      activate(location.hash.slice(1)||'executivo');
    } catch(error){
      $('connection-dot').className='fail';$('connection-text').textContent='API indisponível';
      $('content').innerHTML='<div class="error"><strong>Falha na conexão com o FastAPI</strong>'+esc(error.message)+'<br><button class="button secondary" id="retry">Tentar novamente</button></div>';
      $('retry').addEventListener('click',initialize);
    } finally{
      initialization=null;
      if(!state.ready) $('refresh').disabled=false;
    }
  })();
  return initialization;
}
$('navigation').addEventListener('click',e=>{
  const button=e.target.closest('[data-view]');if(!button)return;
  if(location.hash==='#'+button.dataset.view)activate(button.dataset.view);
  else location.hash=button.dataset.view;
});
window.addEventListener('hashchange',()=>activate(location.hash.slice(1)));
for(const [id,prop] of [['country','country'],['store','store'],['currency','currency']]){
  $(id).addEventListener('change',()=>{state[prop]=$(id).value;if(id==='country'){state.store='';fillGlobal();}loadView();});
}
$('clear-filters').addEventListener('click',()=>{state.country='';state.store='';state.currency='';fillGlobal();loadView();});
$('refresh').addEventListener('click',loadView);
activate(location.hash.slice(1)||'executivo');
initialize();
