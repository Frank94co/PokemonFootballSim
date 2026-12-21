/* One standings and status renderer for every federation, with no remote assets. */
(() => {
  'use strict';
  const esc = x => String(x ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const names={champion:'Campeón / líder',cl:'Champions League',il:'International League',co:'Conference League',up:'Ascenso',playoff:'Playoff / clasificación',playoff_down:'Promoción / permanencia',down:'Descenso'};
  const priority=['champion','cl','il','co','up','playoff_down','playoff','down'];
  function badges(items=[]){
    return items.length?'<span class="league-badges">'+items.filter(b=>names[b.kind]).map(b=>'<span class="league-badge fate-'+b.kind+(b.provisional?' is-provisional':'')+'" title="'+esc(b.detail||b.label)+(b.provisional?' · Provisional':'')+'">'+esc(b.label)+(b.provisional?' *':'')+'</span>').join('')+'</span>':'';
  }
  function legend(rows, meta={}){
    const kinds=new Set(rows.flatMap(r=>(r.statuses||[]).map(b=>b.kind)));
    const marks=priority.filter(k=>kinds.has(k)).map(k=>'<span class="league-legend-item"><i class="fate-'+k+'"></i>'+esc(names[k])+'</span>').join('');
    const msg=meta.international==='archived'?'FIFP '+meta.edition+': clasificación archivada.':meta.international==='projected'?'FIFP '+meta.edition+': proyección según coeficientes, copa y campeones vigentes; puede variar.':meta.international==='pending'?'FIFP '+meta.edition+': todavía no hay datos suficientes para proyectar los clasificados.':'';
    return '<div class="league-key">'+(marks?'<div class="league-legend">'+marks+'</div>':'')+'<p class="league-explainer">'+(meta.closed?'Movimientos definitivos según las inscripciones del siguiente curso. Las marcas con * son provisionales. ':meta.no_movement?'Sin ascensos ni descensos. Las marcas con * son provisionales. ':'* Provisional: las plazas pueden variar por playoffs, filiales y ajustes territoriales. ')+esc(msg)+'</p></div>';
  }
  function standings(rows,meta={},options={}){
    const cell=(v,cls='')=>'<td'+(cls?' class="'+cls+'"':'')+'>'+esc(v??'—')+'</td>';
    const form = v => '<span class="league-form">'+String(v||'').split('').filter(x=>/[GEPWDL]/i.test(x)).slice(-5).map(x=>'<span class="form-'+( /[GW]/i.test(x)?'win':/[ED]/i.test(x)?'draw':'loss')+'">'+esc(x)+'</span>').join('')+'</span>';
    return (options.legend===false?'':legend(rows,meta))+'<div class="table-wrap league-scroll" role="region" aria-label="Tabla de clasificación" tabindex="0"><table class="league-table"><thead><tr>'+['Pos','Equipo','PJ','G','E','P','GF','GC','DG','Pts',...(options.form===false?[]:['Forma'])].map((v,i)=>'<th scope="col"'+(i===1?' class="league-team-cell"':'')+'>'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>{
      const status=r.statuses||[], first=priority.find(k=>status.some(b=>b.kind===k));
      const id=Number(r.id??r.team_id), name=r.name??r.team;
      const team=options.participantLink?'<button type="button" class="league-team-link" data-participant="'+Number(r.participant)+'">'+esc(name)+'</button>':options.link&&Number.isInteger(id)?'<button type="button" class="league-team-link" data-league-team="'+id+'">'+esc(name)+'</button>':esc(name);
      const context=[r.split_block==='A'?'Grupo por el ascenso / título':r.split_block==='B'?'Grupo por la permanencia':'',r.city,r.side?(r.side==='W'?'Oeste':'Este'):'',r.reserve?'Filial':''].filter(Boolean).join(' · ');
      return '<tr class="'+(first?'league-row fate-'+first:'')+(r.split_block==='B'&&r.position===7?' split-boundary':'')+'"'+'><td class="league-pos">'+esc(r.position)+'</td><td class="league-team-cell">'+team+(context?'<small class="league-team-context">'+esc(context)+'</small>':'')+badges(status)+'</td>'+[r.played,r.won,r.drawn,r.lost,r.gf,r.ga??r.gc,(r.gd>0?'+':'')+r.gd].map(v=>cell(v)).join('')+cell(r.points,'league-points')+(options.form===false?'':'<td>'+form(r.form)+'</td>')+'</tr>';
    }).join('')+'</tbody></table></div>';
  }
  function bind(root,callback){root.querySelectorAll('[data-league-team]').forEach(b=>b.addEventListener('click',()=>callback(Number(b.dataset.leagueTeam))))}
  function champion(name,label='Campeón'){return '<div class="league-champion"><small>'+esc(label)+'</small><strong>'+esc(name)+'</strong></div>';}
  function matchRow(home,away,score,options={}){
    const handler=options.handler==='openMatch'?'openMatch':'matchDetail';
    const id=Number(options.id);
    const result='<span>'+esc(score)+'</span>'+(options.penalties?'<small>'+esc(options.penalties)+'</small>':'');
    const control=Number.isInteger(id)&&options.id!=null?'<button type="button" class="league-result" onclick="'+handler+'('+id+')" aria-label="Detalle del partido">'+result+'</button>':'<span class="league-result">'+result+'</span>';
    return '<div class="league-match"><div class="league-side league-home'+(options.winner==='home'?' league-winner':'')+'">'+home+'</div>'+control+'<div class="league-side league-away'+(options.winner==='away'?' league-winner':'')+'">'+away+'</div>'+(options.meta?'<div class="league-match-meta">'+esc(options.meta)+'</div>':'')+'</div>';
  }
  function plainTable(headers,rows){
    return '<div class="table-wrap league-generic" role="region" aria-label="'+esc(headers.join(', '))+'" tabindex="0"><table><thead><tr>'+headers.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  }
  window.LeagueUI={standings,legend,badges,bind,champion,matchRow,plainTable};
})();
