/** Stable traces; never reconstruct the figure during playback. */
export class Plot {
  constructor(element) { this.element = element; this.chain = Promise.resolve(); this.version = 0; this.pending = null; this.lastKey = ''; this.traceKeys=[]; }
  async initialize() {
    const trace = (name, size, color, opacity) => ({type:'scatter3d', mode:'markers', name,
      x:[],y:[],z:[], marker:{size,color,opacity}, hoverinfo:'skip'});
    await Plotly.newPlot(this.element, [trace('Context',2,'#8492a6',.22), trace('Sample colors',4,[],1),
      trace('Selected range',6,[],1), trace('Active sample',10,[],1)], {
      paper_bgcolor:'#141f32',plot_bgcolor:'#141f32',font:{color:'#c8d8ed'},
      margin:{l:0,r:0,t:15,b:0},showlegend:false,uirevision:'camera',
      scene:{aspectmode:'cube',bgcolor:'#141f32',xaxis:{title:'Hue',range:[0,1]},
        yaxis:{title:'Saturation',range:[0,1]},zaxis:{title:'Value',range:[0,1]}}},
      {responsive:true,displaylogo:false});
  }
  reset() {
    this.version++; this.lastKey=''; this.pending=null; this.traceKeys=[];
    const version=this.version;
    this.chain = this.chain.catch(()=>{}).then(async()=>{
      if(version!==this.version) return;
      await Plotly.restyle(this.element,{x:[[]],y:[[]],z:[[]]},[0,1,2,3]);
      this.traceKeys=[]; this.lastKey='';
    });
  }
  update(samples, selected, range) {
    const key = `${this.version}:${samples.length}:${selected.start}:${selected.end}:${selected.active}:${range}`;
    if (key === this.lastKey) return;
    this.lastKey = key;
    this.pending = {samples, selected, range, version:this.version};
    if (this.running) return;
    this.running = true;
    this.chain = this.chain.catch(()=>{}).then(async()=>{
      while (this.pending) {
        const item = this.pending; this.pending=null;
        if (item.version !== this.version) continue;
        const {samples:s,selected:v,range:r} = item;
        const groups = [s,s.slice(v.start,v.end),s.slice(Math.max(v.start,r[0]),Math.min(v.end,r[1]+1)),
          v.active < 0 ? [] : [s[v.active]]];
        const keys=[`${item.version}:${s.length}`,`${item.version}:${v.start}:${v.end}`,
          `${item.version}:${v.start}:${v.end}:${r}`,`${item.version}:${v.active}`];
        const changed=keys.map((key,i)=>key===this.traceKeys[i]?-1:i).filter(i=>i>=0);
        if(!changed.length) continue;
        this.traceKeys=keys;
        await Plotly.restyle(this.element,{
          x:changed.map(i=>groups[i].map(p=>p.hsv[0])), y:changed.map(i=>groups[i].map(p=>p.hsv[1])),
          z:changed.map(i=>groups[i].map(p=>p.hsv[2])),
          'marker.color':changed.map(i=>i===0?'#8492a6':groups[i].map(p=>`rgb(${p.rgb.join(',')})`)),
          'marker.line.color':changed.map(i=>['#8492a6','#141f32','#d9e6f6','#ffffff'][i]),
          'marker.line.width':changed.map(i=>[0,0,1,3][i])},changed);
      }
    }).finally(()=>{this.running=false;});
    this.chain.catch(error=>{this.element.dispatchEvent(new CustomEvent('plot-error',{detail:error}));});
  }
}