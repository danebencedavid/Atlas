(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('explore-data').textContent);
  const {days, end, history, baseline, books} = data;
  const root = document.getElementById('explorer');
  const get = id => document.getElementById(id);
  const startYear = Math.min(...Object.values(history).map(rows=>rows[0][0]));
  const date = s => new Date(s + 'T00:00:00Z');
  const iso = dt => dt.toISOString().slice(0,10);
  const shift = (s, n) => iso(new Date(+date(s) + n * 86400000));
  const label = (s, options={day:'numeric', month:'long', year:'numeric'}) =>
    date(s).toLocaleDateString('en-GB', {...options, timeZone:'UTC'});
  const fmt = (v, unit='') => v == null ? '—' : v.toFixed(1) + unit;
  const sum = xs => xs.reduce((a,b)=>a+b,0);
  const avg = xs => xs.length ? sum(xs) / xs.length : null;
  const options = (pairs, selected) => pairs.map(([v,t]) =>
    `<option value="${v}" ${v===selected?'selected':''}>${t}</option>`).join('');
  const views = Array.from(document.querySelectorAll('[data-explore-view]'));
  const stat = (title, value, note='') => `<div class="archive-stat"><span>${title}</span><strong>${value}</strong><small>${note}</small></div>`;
  const stats = items => `<div class="archive-summary">${items.join('')}</div>`;
  const heading = note => `<header class="page-intro">
    <div class="eyebrow">Debrecen, Hungary · Through ${end}</div>
    <h1>${viewTitle}</h1><p>${note}</p>
  </header>`;
  const panel = (title, note='') => `<div class="almanac-panel-header"><h2>${title}</h2><span>${note}</span></div>`;
  const latest = '<button class="ex-button" id="latest">Latest day</button>';
  const datePicker = (name, min, extra='') => `<div class="almanac-controls">
    <label class="archive-control"><span>${name}</span><input id="date" type="date" min="${min}" max="${end}" value="${selected}"></label>
    ${latest}${extra}
  </div>`;
  const table = (titles, rows) => `<div class="table-scroll"><table>
    <thead><tr>${titles.map(t=>`<th scope="col">${t}</th>`).join('')}</tr></thead><tbody>${rows}</tbody>
  </table></div>`;
  const metrics = {
    min:['Daily low','°C'], mean:['Mean temperature','°C'], max:['Daily high','°C'],
    rain:['Precipitation',' mm'], gust:['Peak gust',' m/s']
  };
  let viewTitle;
  const keys = Object.keys(days).sort();
  const first = keys[0] || end;
  const months = [];
  for(let m=end.slice(0,7); m>=first.slice(0,7); m=shift(m+'-01',-1).slice(0,7))
    months.push([m, label(m+'-01',{month:'long',year:'numeric'})]);
  let selected = end, field = 'mean', bookYear = end.slice(0,4);
  function paint(value, metric) {
    if (value==null) return 'missing';
    const cuts = {min:[-10,-5,0,5,10,15],mean:[-5,0,5,10,15,20,25],max:[0,5,10,15,20,25,30],
      rain:[0.1,1,5,10,20,30],gust:[3,6,9,12,15,20]};
    const palette = metric==='rain' || metric==='gust' ? 'water' : metric==='min'?'frost':'heat';
    return palette + cuts[metric].filter(t=>value>=t).length;
  }
  function streaks() {
    const rules = [['Frost','min',v=>v<0,'Low below 0°C'],['Dry','rain',v=>v<1,'Under 1 mm'],
      ['Wet','rain',v=>v>=1,'At least 1 mm'],['Hot','max',v=>v>=30,'High of 30°C or more']];
    return rules.map(([title,k,match,note])=>{
      let n=0, best=0, from, last;
      for (const day of keys) {
        if(day>selected) break;
        if(!last || shift(last,1)!==day) n=0;
        const value = days[day][k];
        n=value!=null && match(value)?n+1:0;
        if(n>best){best=n;from=shift(day,1-best);}
        last=day;
      }
      const current=days[selected]?.[k]==null?'—':n;
      return `<tr><th>${title}<small>${note}</small></th><td>${current}</td><td>${best || '—'}</td>
        <td>${from?`<button class="text-btn" data-pick="${from}">${from}</button>`:'—'}</td></tr>`;
    }).join('');
  }
  function calendarView(frost) {
    if(frost) field='min';
    const m=selected.slice(0,7), start=m+'-01', r=days[selected];
    const week=(date(start).getUTCDay()+6)%7;
    const monthDays=keys.filter(k=>k.startsWith(m) && days[k].min!=null);
    const frozen=monthDays.filter(k=>days[k].min<0);
    const nav=months.findIndex(x=>x[0]===m);
    let cells='<span></span>'.repeat(week);
    for(let d=start; d.startsWith(m); d=shift(d,1)){
      const v=days[d]?.[field], text=fmt(v,metrics[field][1]);
      cells+=`<button class="ex-day ${paint(v,field)}" data-pick="${d}" aria-label="${d} ${text}" aria-pressed="${selected===d}" ${d>end||d<first?'disabled':''}>
        <span>${Number(d.slice(8))}</span><b>${fmt(v)}</b></button>`;
    }
    const daily=r ? `<ul class="almanac-records">${Object.entries(metrics).map(([k,[name,u]])=>
      `<li><span>${name}</span><strong>${fmt(r[k],u)}</strong></li>`).join('')}</ul>
      <p class="story-caption">${r.n} of ${r.expected} time slots recorded.${r.lowAt?' Low at '+r.lowAt+'.':''}</p>`:
      '<p>No usable station record for this date.</p>';
    const scale=field==='min'?[-12,-7,-2,0,6,12,17]:field==='rain'?[0,0.5,2,6,12,25,35]:field==='gust'?[1,4,7,10,13,16,22]:[-8,-2,3,7,12,17,22,27,32];
    const frostCount = `${frozen.length} frost days in ${monthDays.length} days with readings`;
    return heading(frost?
      'Blue dates mark days when Debrecen Airport recorded a temperature below 0°C. Select a day to see the lowest reading and its time.':
      'Select a day to see airport measurements and the weather streaks leading up to it.') +
      `<div class="almanac-controls">
        <div class="ex-month">
          <button class="ex-button" id="prev" aria-label="Previous month" ${nav>=months.length-1?'disabled':''}>←</button>
          <label class="almanac-select"><span>Month</span><select id="month">${options(months,m)}</select></label>
          <button class="ex-button" id="next" aria-label="Next month" ${nav<=0?'disabled':''}>→</button>
        </div>
        ${frost?'':`<label class="almanac-select"><span>Measurement</span><select id="field">${options(Object.entries(metrics).map(([k,v])=>[k,v[0]]),field)}</select></label>`}
        ${latest}
      </div>
      <section class="almanac-panel">
        ${panel(months[nav][1],frostCount)}
        <div class="ex-split">
          <div>
            <div class="ex-week">${['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(w=>`<span>${w}</span>`).join('')}</div>
            <div class="ex-grid">${cells}</div>
            <div class="ex-legend">
              <span>${metrics[field][0]} (${metrics[field][1].trim()})</span>
              <span class="ex-swatches">${[...new Set(scale.map(v=>paint(v,field)))].map(c=>`<i class="${c}"></i>`).join('')}</span>
              <span>${field==='min'?'Blue below 0°C':'Low to high'}</span><span>— No reading</span>
            </div>
          </div>
          <aside class="ex-detail" aria-live="polite">
            <div class="eyebrow">Selected day</div><h3>${label(selected)}</h3>${daily}
            <div class="ex-links"><a class="archive-open" href="#history">On this day →</a>
              ${data.reports.includes(selected)?`<a class="archive-open" href="archive/daily/${selected}/index.html">Saved report →</a>`:''}
            </div>
          </aside>
        </div>
      </section>
      ${streakPanel()}`;
  }
  function streakPanel(){
    return `<section class="almanac-panel">
        ${panel('Weather Streaks',`${first} to ${selected}`)}
        ${table(['Condition','Current','Longest','Started'],streaks())}
        <p class="story-caption">Counts are in consecutive local days. Missing dates end a run. Select a start date to inspect it.</p>
      </section>`;
  }
  function streakView(){
    return heading('Compare streaks ending on the selected day with the longest runs recorded through that date.') +
      datePicker('Through date',first) + streakPanel();
  }
  function past(day){
    return (history[day.slice(5)]||[]).filter(row=>row[0]<Number(day.slice(0,4)));
  }
  function normal(day, column) {
    const values=past(day).filter(([y])=>y>=baseline[0] && y<=baseline[1]).map(row=>row[column]).filter(Number.isFinite);
    return values.length>=Math.ceil((baseline[1]-baseline[0]+1)*0.8)?avg(values):null;
  }
  function historyView(){
    const sample=past(selected), temps=sample.filter(r=>r[1]!=null), rain=sample.filter(r=>r[2]!=null);
    const sorted=temps.slice().sort((a,b)=>a[1]-b[1]);
    const extreme=row=>row?fmt(row[1],'°C')+' · '+row[0]:'—';
    const observed=days[selected]?.mean, ref=normal(selected,1);
    const limit=Math.max(1,...temps.map(row=>Math.abs(row[1])));
    const bars=sample.map(([year,temp])=>{
      const hint=year+' · '+fmt(temp,'°C');
      return `<div title="${hint}" aria-label="${hint}">${bar(temp,limit)}</div>`;
    }).join('');
    const earliest=Number.isFinite(startYear)?startYear+'-01-01':first;
    const link=selected>=first?'<a class="archive-open" href="#calendar">Show in calendar →</a>':'';
    return heading('Compare the selected day at Debrecen Airport with earlier years of ERA5 reanalysis for the same calendar date.')+
      datePicker('Calendar date',earliest,link)+
      `<section class="almanac-panel">${panel(label(selected),temps.length+' earlier years with temperature data')}
      ${stats([stat('Airport mean',fmt(observed,'°C'),'Station measurement'),stat('ERA5 normal',fmt(ref,'°C'),baseline.join('–')),
        stat('Wet days',rain.length?rain.filter(r=>r[2]>=1).length+' / '+rain.length:'—','At least 1 mm in ERA5')])}
      ${observed==null?'<p>No qualifying airport observation for the selected date.</p>':''}
      ${panel('Historical Daily Means','ERA5 · °C')}
      ${temps.length?chart(bars,limit,sample[0][0],sample.at(-1)[0]):'<p>No earlier temperature values for this date.</p>'}
      <p class="ex-note">Coldest ${extreme(sorted[0])} &nbsp; · &nbsp; Warmest ${extreme(sorted.at(-1))}</p>
      <details><summary>All historical values</summary>
      ${table(['Year','Mean °C','Rain mm'],sample.slice().reverse().map(([y,t,r])=>`<tr><th>${y}</th><td>${fmt(t)}</td><td>${fmt(r)}</td></tr>`).join(''))}
      </details><p class="story-caption">February 29 uses leap years only. A normal requires 80% of reference years.</p></section>`;
  }

  function bar(value,limit){
    if(value==null) return '';
    return `<i class="${value<0?'negative':'positive'}" style="height:${Math.abs(value)*50/limit}%"></i>`;
  }
  function chart(bars,limit,start,finish){
    return `<div class="ex-chart">
      <div class="ex-axis"><span>+${fmt(limit)}</span><span>0</span><span>−${fmt(limit)}</span></div>
      <div class="ex-bars">${bars}</div>
      <div class="ex-dates"><span>${start}</span><span>${finish}</span></div>
    </div>`;
  }
  function seasonView(){
    const month=Number(selected.slice(5,7)), year=Number(selected.slice(0,4));
    const i=Math.floor((month%12)/3), title=['Winter','Spring','Summer','Autumn'][i];
    const start=String(year-(month<3?1:0))+'-'+['12','03','06','09'][i]+'-01';
    const rows=[];
    for(let d=start; d<=selected; d=shift(d,1)) rows.push({date:d,day:days[d],t:normal(d,1),p:normal(d,2)});
    const pairs=rows.filter(r=>r.day?.mean!=null && r.t!=null);
    const wet=rows.filter(r=>r.day?.rain!=null && r.p!=null);
    const frost=rows.filter(r=>r.day?.min!=null);
    const total=wet.length?sum(wet.map(r=>r.day.rain)):null;
    const departure=avg(pairs.map(r=>r.day.mean-r.t));
    const historical=[];
    const observed=avg(pairs.map(r=>r.day.mean));
    if(pairs.length && Number.isFinite(startYear)){
      for(let y=startYear;y<Number(start.slice(0,4));y++){
        const values=pairs.map(r=>{
          const targetYear=y+Number(r.date.slice(0,4))-Number(start.slice(0,4));
          return past(r.date).find(row=>row[0]===targetYear)?.[1];
        });
        if(values.every(Number.isFinite)) historical.push(avg(values));
      }
    }
    const max=Math.max(1,...pairs.map(r=>Math.abs(r.day.mean-r.t)));
    const bars=rows.map(({date:d,day,t})=>{
      const v=day?.mean!=null && t!=null?day.mean-t:null;
      const hint=d+' · '+fmt(v,'°C');
      return `<button data-pick="${d}" title="${hint}" aria-label="${hint}" ${d<first?'disabled':''}>${bar(v,max)}</button>`;
    }).join('');
    return heading('Track the season through a selected date. Each comparison uses matching days with both airport measurements and ERA5 values.')+
      datePicker('Through date',first)+
      `<section class="almanac-panel">${panel(title,label(start)+' – '+label(selected))}
      ${stats([stat('Mean departure',fmt(departure,'°C'),pairs.length+' / '+rows.length+' days paired'),
        stat('Rainfall',fmt(total,' mm'),fmt(wet.length?sum(wet.map(r=>r.p)):null,' mm')+' normal · '+wet.length+' paired days'),
        stat('Frost days',frost.length?frost.filter(r=>r.day.min<0).length:'—',frost.length+' days with lows'),
        stat('Cooler ERA5 seasons',historical.length?historical.filter(v=>v<observed).length+' / '+historical.length:'—','Same dates vs airport mean')])}
      ${panel('Daily Temperature Departures',baseline.join('–')+' reference · °C')}
      ${chart(bars,max,start,selected)}
      <p class="ex-note">Red marks days above the reference mean and blue marks days below. Select a bar to change the end date.</p>
      <details><summary>Daily measurements and reference values</summary>
      ${table(['Date','Mean °C','Ref °C','Rain mm','Ref mm'],rows.map(r=>`<tr><th>${r.date}</th><td>${fmt(r.day?.mean)}</td><td>${fmt(r.t)}</td><td>${fmt(r.day?.rain)}</td><td>${fmt(r.p)}</td></tr>`).join(''))}
      </details><p class="story-caption">Unpaired dates are excluded. Gridded climate values and point observations can differ even under the same conditions.</p></section>`;
  }
  function annual(){
    const b=books[bookYear];
    const record=(k,title,u)=>stat(title,fmt(b.extremes[k]?.[0],u),b.extremes[k]?.[1]||'No evidence');
    const run=k=>b[k].days?b[k].days+' days from '+b[k].start:'No qualifying run';
    return heading('Explore daily temperatures, monthly observations and the longest runs of frost and dry weather at Debrecen Airport.')+
      `<div class="almanac-controls">
        <label class="almanac-select"><span>Year</span><select id="book">${options(Object.keys(books).reverse().map(y=>[y,y]),bookYear)}</select></label>
        <a class="ex-button" download href="yearbook-${bookYear}.pdf">Download PDF ↓</a>
      </div>
      <section class="almanac-panel">
        ${panel('Through '+label(b.through),`${b.count} of ${b.expected} days with mean temperature`)}
        ${stats([record('min','Lowest','°C'),record('max','Highest','°C'),record('rain','Wettest',' mm'),record('gust','Peak gust',' m/s')])}
        ${panel('Daily Mean Temperature','Debrecen Airport · °C')}
        <div class="ex-year">${b.months.map((m,i)=>{
          const stamps=Array.from({length:m.days},(_,j)=>bookYear+'-'+String(i+1).padStart(2,'0')+'-'+String(j+1).padStart(2,'0'));
          return `<div><small>${m.name}</small>${stamps.map(d=>`<button data-calendar="${d}" aria-label="${d} ${fmt(days[d]?.mean,'°C')}" title="${d} · ${fmt(days[d]?.mean,'°C')}" class="${paint(days[d]?.mean,'mean')}" ${!days[d]?'disabled':''}></button>`).join('')}</div>`;
        }).join('')}</div>
        <p class="ex-note">Blue indicates colder days, red indicates warmer days and gray indicates gaps. Select a day to open the calendar.</p>
        <ul class="almanac-records"><li><strong>Longest frost run</strong><span>${run('frost')}</span></li>
        <li><strong>Longest dry run</strong><span>${run('dry')}</span></li></ul>
      </section>
      <section class="almanac-panel">${panel('Monthly Observations','Available days only')}
        ${table(['Month','Mean °C','Rain mm','Frost days'],b.months.map(m=>`<tr><th>${m.name}</th><td>${fmt(m.mean)} <small>${m.tempN}/${m.days} days</small></td>
          <td>${fmt(m.rain)} <small>${m.rainN}/${m.days} days</small></td><td>${m.frost??'—'} <small>${m.lowN}/${m.days} days</small></td></tr>`).join(''))}
      </section>`;
  }
  function render(){
    const activeView=views.find(view=>view.hash===location.hash) || views[0];
    const mode=activeView.dataset.exploreView;
    viewTitle=activeView.querySelector('strong').textContent;
    for(const view of views){
      if(view===activeView) view.setAttribute('aria-current','page');
      else view.removeAttribute('aria-current');
    }
    if(mode!=='history' && selected<first) selected=end;
    document.title=viewTitle+' | Atlas';
    document.querySelector('.breadcrumbs strong').textContent=viewTitle;
    const content=({history:historyView,season:seasonView,yearbook:annual,streaks:streakView}[mode]||(()=>calendarView(mode==='frost')))();
    root.innerHTML=`${content}
      <p class="story-caption">Debrecen Airport · Local days in Europe/Budapest. Each station measurement requires at least ${data.minimum}% of expected time slots. Rain totals cover recorded intervals. Climate reference from ERA5 via Open-Meteo. Dashes indicate missing values.</p>`;
    const monthIndex=months.findIndex(([m])=>m===selected.slice(0,7));
    function move(m){selected=m===end.slice(0,7)?end:m===first.slice(0,7)?first:m+'-01';render();}
    if(get('prev')) get('prev').onclick=()=>move(months[monthIndex+1][0]);
    if(get('next')) get('next').onclick=()=>move(months[monthIndex-1][0]);
    if(get('month')) get('month').onchange=e=>move(e.target.value);
    if(get('field')) get('field').onchange=e=>{field=e.target.value;render();};
    if(get('date')) get('date').onchange=e=>{if(e.target.value && e.target.validity.valid){selected=e.target.value;render();}};
    if(get('latest')) get('latest').onclick=()=>{selected=end;render();};
    if(get('book')) get('book').onchange=e=>{bookYear=e.target.value;render();};
    root.querySelectorAll('[data-pick]').forEach(el=>el.onclick=()=>{
      selected=el.dataset.pick;
      if(mode==='streaks'){location.hash='calendar';return;}
      render();
      root.querySelector('[data-pick="'+selected+'"]')?.focus({preventScroll:!el.classList.contains('text-btn')});
    });
    root.querySelectorAll('[data-calendar]').forEach(el=>el.onclick=()=>{selected=el.dataset.calendar;location.hash='calendar';});
  }
  window.addEventListener('hashchange',()=>{
    field='mean';
    render();
    get('main-content').focus({preventScroll:true});
    window.scrollTo(0,0);
  });
  render();
})();
