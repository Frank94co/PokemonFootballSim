(()=> {
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=x=>x==null?'—':esc(x);
const status={finished:'Finalizado',scheduled:'Programado',in_progress:'En juego',postponed:'Aplazado',cancelled:'Cancelado'};
const types={goal:['⚽','Gol'],own_goal:['⚽','Gol en propia puerta'],penalty:['⚽','Gol de penalti'],yellow_card:['🟨','Tarjeta amarilla'],red_card:['🟥','Tarjeta roja'],substitution:['⇄','Sustitución']};
function date(x,onlyDate=false){if(!x)return '';if(/^\d{4}-\d{2}-\d{2}$/.test(x)){x+='T12:00:00';onlyDate=true}const d=new Date(x);return Number.isNaN(+d)?'':d.toLocaleString('es-CO',onlyDate?{day:'numeric',month:'short',year:'numeric'}:{day:'numeric',month:'long',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})}
function event(e){const [icon,label]=types[e.type]??['·','Incidencia'];return '<strong><span class="mc-icon">'+icon+'</span> '+esc(e.player_dorsal?'#'+e.player_dorsal+' ':'')+esc(e.player||'Jugador no registrado')+'</strong><small>'+label+(e.type==='substitution'?' · Entra':'')+'</small>'+(e.player_out?'<small class="mc-out">Sale: '+esc(e.player_out_dorsal?'#'+e.player_out_dorsal+' ':'')+esc(e.player_out)+'</small>':'')}
function score(m){return m.home_score==null||m.away_score==null?'VS':fmt(m.home_score)+' : '+fmt(m.away_score)}
function kicks(seq){return [...(seq||'')].filter(c=>c==='G'||c==='F').map(c=>'<span class="'+(c==='G'?'':'miss')+'" title="'+(c==='G'?'Gol':'Fallado')+'">'+(c==='G'?'✓':'×')+'</span>').join('')}
let dlg,callback;
function context(value){return '<small class="mc-category">'+esc(value||'Categoría no registrada')+'</small>'}
const positions=[['GK','Portería'],['DEF','Defensa'],['MID','Centrocampo'],['FWD','Delantera']];
function player(p){return '<span class="mc-player"><b class="mc-number">'+fmt(p.number??p.dorsal)+'</b><span>'+esc(p.name)+'</span></span>'}
function formationCard(t){
 const xi=(t.starters||[]).filter(Boolean),bench=(t.bench||[]).filter(Boolean);
 const rows=positions.map(([key,label])=>({key,label,players:xi.filter(p=>p.position===key)}));
 const unknown=xi.filter(p=>!positions.some(([key])=>key===p.position));
 const derived=xi.length===11&&rows[0].players.length===1&&unknown.length===0&&rows.slice(1).every(r=>r.players.length)?rows.slice(1).map(r=>r.players.length).join('-'):null;
 const shape=t.formation||derived;
 return '<div class="mc-lineup-side"><div class="mc-lineup-header"><strong>'+esc(t.name)+'</strong><span class="mc-shape">'+esc(shape||'Esquema no registrado')+'</span></div>'+
 '<div class="mc-pitch" aria-label="Once inicial de '+esc(t.name)+'">'+rows.slice().reverse().filter(r=>r.players.length).map(r=>'<div class="mc-pitch-row"><span class="mc-position-label">'+r.label+'</span><div class="mc-line">'+r.players.map(player).join('')+'</div></div>').join('')+
 (unknown.length?'<div class="mc-pitch-row"><span class="mc-position-label">Sin posición registrada</span><div class="mc-line">'+unknown.map(player).join('')+'</div></div>':'')+
 (!xi.length?'<p>No hay titulares registrados.</p>':'')+'</div><div class="mc-lineup-total">'+xi.length+' titulares · '+bench.length+' suplentes</div>'+
 '<details class="mc-bench" open><summary>Suplentes</summary>'+ (bench.length?bench.map(p=>'<div class="mc-bench-player">'+player(p)+'<small>'+esc(p.position||'—')+'</small></div>').join(''):'<p>No se registraron suplentes.</p>')+'</details></div>';
}
function lineups(m){
 if(!Array.isArray(m.lineups)||!m.lineups.length)return '<h3>Alineaciones</h3><div class="mc-empty">'+(m.status==='finished'?'No se archivó la alineación de este partido.':'Las alineaciones se registrarán al disputar el partido.')+'</div>';
 return '<h3>Alineaciones iniciales</h3><div class="mc-lineups">'+m.lineups.map(formationCard).join('')+'</div>';
}
function open(m,load){
 if(!dlg){dlg=document.createElement('dialog');dlg.className='mc-dialog';dlg.setAttribute('aria-label','Ficha del partido');document.body.append(dlg);dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});}
 callback=load;
 const p=m.penalties,agg=m.aggregate;
 const global=agg?'Global: '+esc(agg.home_id===m.home_id?m.home:m.away)+' '+fmt(agg.home)+' – '+fmt(agg.away)+' '+esc(agg.away_id===m.away_id?m.away:m.home):'';
 const result=[global,m.tie_winner?(m.round==='playoff_round'||m.aggregate?'Clasifica: ':'Ganador: ')+esc(m.tie_winner)+(m.tie_reason?' · '+esc(m.tie_reason):''):''].filter(Boolean).join('<br>');
 let lineup='<div class="mc-lineup-section">'+lineups(m)+'</div>';
 let timeline=(m.events||[]).map(e=>{const left=e.is_home??((e.team_id??e.team)===m.home_id),goal=['goal','own_goal','penalty'].includes(e.type);return '<div class="mc-event '+(goal?'mc-goal':'')+'"><div class="mc-l">'+(left?event(e):'')+'</div><div class="mc-min">'+fmt(e.minute)+'′</div><div class="mc-r">'+(!left?event(e):'')+'</div></div>'}).join('');
 dlg.innerHTML='<div class="mc-hero"><div class="mc-hero-top"><div class="mc-competition">'+esc(m.competition||'Partido')+(m.season?' · '+esc(m.season):'')+'</div><button class="mc-close" type="button">Cerrar ✕</button></div><div class="mc-stage">'+esc(m.stage||'Partido')+(m.leg?' · '+esc(m.leg):'')+'</div><div class="mc-meta">'+[m.rivalry,date(m.date),m.venue,m.attendance!=null?Number(m.attendance).toLocaleString("es-CO")+" espectadores":null].filter(Boolean).map(esc).join(' · ')+'</div><div class="mc-scoreboard"><div class="mc-teamname"><span class="mc-team-label">Local</span>'+esc(m.home)+context(m.home_category)+'</div><div><div class="mc-scorebox">'+score(m)+'</div><span class="mc-status">'+esc(status[m.status]||'Partido')+'</span></div><div class="mc-teamname"><span class="mc-team-label">Visitante</span>'+esc(m.away)+context(m.away_category)+'</div></div>'+(result?'<div class="mc-result">'+result+'</div>':'')+(m.other_leg_id!=null?'<button class="mc-other">Ver partido de '+(m.leg==='Ida'?'vuelta':'ida')+' →</button>':'')+'</div><div class="mc-body"><div role="navigation" class="mc-section-nav" aria-label="Secciones de la ficha"><button type="button" data-mc-target=".mc-event-section">Cronología</button><button type="button" data-mc-target=".mc-lineup-section">Alineaciones</button></div>'+(p?'<div class="mc-penalty">Tanda de penaltis <strong>'+fmt(p.home_score)+' – '+fmt(p.away_score)+'</strong>'+((p.home_seq||p.away_seq)?'<div class="mc-kicks"><div>'+kicks(p.home_seq)+'</div><div>'+kicks(p.away_seq)+'</div></div>':'')+'</div>':'')+'<div class="mc-event-section"><h3>Cronología del partido</h3>'+(m.archive_missing?'<div class="mc-empty">Edición antigua: no se archivaron alineaciones ni incidencias.</div>':timeline?'<div class="mc-head"><div>'+esc(m.home)+'</div><div></div><div>'+esc(m.away)+'</div></div><div class="mc-timeline">'+timeline+'</div>':'<div class="mc-empty">'+(m.status==='finished'?'No se registraron incidencias en este partido.':'Las incidencias estarán disponibles después de disputarse.')+'</div>')+'</div>'+lineup+'</div>';
 dlg.querySelector('.mc-close').onclick=()=>dlg.close();const other=dlg.querySelector('.mc-other');if(other)other.onclick=()=>callback?.(m.other_leg_id);
 dlg.querySelectorAll('[data-mc-target]').forEach(b=>b.onclick=()=>dlg.querySelector(b.dataset.mcTarget)?.scrollIntoView({block:'start'}));
 if(!dlg.open)dlg.showModal();dlg.scrollTop=0;
}
function playoffs(container,ties,year,load){
 const divisions=[...new Set(ties.map(t=>t.division))].sort((a,b)=>a-b);
 container.innerHTML='<div class="mc-playoffs"><h2>Playoffs de ascenso y permanencia · '+esc(year)+'</h2><p>'+ties.length+' '+(ties.length===1?'cruce registrado':'cruces registrados')+' · '+ties.reduce((n,t)=>n+t.matches.length,0)+' partidos</p>'+(ties.length?'<div class="mc-filter"><label>División de referencia <select><option value="">Todas</option>'+divisions.map(d=>'<option value="'+Number(d)+'">División '+esc(d)+'</option>').join('')+'</select></label></div><div class="mc-tielist"></div>':'<div class="mc-empty">No hay playoffs registrados para esta temporada y rama. Si corresponde, se disputan al cerrar la temporada.</div>')+'</div>';
 if(!ties.length)return;
 const list=container.querySelector('.mc-tielist'),select=container.querySelector('select');
 function render(){let prev=null;list.innerHTML=ties.filter(t=>!select.value||Number(select.value)===t.division).map(t=>{
 const title=(prev!==t.division?'<div class="mc-tiegroup">División '+esc(t.division)+'</div>':'');prev=t.division;const a=t.aggregate;
 return title+'<article class="mc-tie"><div class="mc-tie-title"><span>'+esc(t.stage)+'</span>'+ (t.winner?'<span class="mc-winner">✓ '+esc(t.winner)+' · '+esc(t.reason||'Clasifica')+'</span>':'')+'</div>'+t.matches.map((m,i)=>'<div class="mc-legmeta">'+(t.matches.length>1?(i?'Vuelta':'Ida')+' · ':'')+esc(date(m.date,true))+(m.penalties?' · Penaltis '+fmt(m.penalties.home_score)+'–'+fmt(m.penalties.away_score):'')+'</div><div class="mc-legrow"><span>'+esc(m.home)+'</span><button data-match="'+Number(m.id)+'" title="Ver ficha del partido">'+score(m)+'</button><span>'+esc(m.away)+'</span></div>').join('')+(a?'<div class="mc-tie-agg">Global · '+esc(t.matches[0].home)+' '+fmt(a.home)+' : '+fmt(a.away)+' '+esc(t.matches[0].away)+'</div>':'')+'</article>'
 }).join('');list.querySelectorAll('[data-match]').forEach(b=>b.onclick=()=>load(Number(b.dataset.match)))}
 select.onchange=render;render();
}
window.MatchCenter={open,playoffs};
})();
