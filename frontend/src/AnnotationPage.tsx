import { useState } from 'react'
import { useApi } from './api'
import { BarChart3, Layers, MessagesSquare, ShieldAlert } from 'lucide-react'
import { Chart, chartBase } from './ui'
import './annotations.css'

type Term = {term: string, samples: number, cells: number[]}

const number = (n: number) => n.toLocaleString('zh-CN')
const percent = (n: number, base: number) => base ? (100*n/base).toFixed(1)+'%' : '—'

export default function AnnotationPage({ revision }: { revision: number }) {
  const [limit,setLimit] = useState(5)
  const [focus,setFocus] = useState('')
  const [counts, setCounts] = useState(false)
  const { data, error } = useApi<{total: number, cells: number[], terms: Term[]}>('/annotations', revision)
  if (error) return <p role="alert">{error}</p>
  if (!data) return <p role="status">正在读取标注结果…</p>
  const [a,b,c,d] = data.cells
  const total = a+b+c+d
  const terms = data.terms.slice(0,limit)
  const selected = terms.find(t=>t.term===focus)
  const [normal,normalHostile,meme,memeHostile] = selected?.cells ?? data.cells
  const groups = [{name:'非梗化标记', neutral:normal, hostile:normalHostile}, {name:'梗化标记', neutral:meme, hostile:memeHostile}]
  return <section className="ann">
    <p className="ann-source">梗化和恶意占比均按两项标记齐全的记录计算。</p>
    <div className="ann-summary">
      <article><span><Layers size={17}/> 已有标记记录</span><strong>{number(total)}</strong><small>覆盖全部 {number(data.total)} 条语料的 {percent(total,data.total)}</small></article>
      <article><span><MessagesSquare size={17}/> 梗化标记占比</span><strong>{percent(c+d,total)}</strong><small>{number(c+d)} 条记录</small></article>
      <article><span><ShieldAlert size={17}/> 恶意标记占比</span><strong>{percent(b+d,total)}</strong><small>{number(b+d)} 条记录</small></article>
    </div>
    <div className="ann-layout">
    <section className="ann-chart ann-rank"><header><div><h2><BarChart3 size={20}/> 检索词样本量</h2><p>按标记齐全的记录数排序；点击条形查看该词的标记比例。</p></div>
      <div className="ann-switch" aria-label="显示名次">{[5,10].map(n=><button key={n} aria-pressed={limit===n} onClick={()=>{setLimit(n);if(!data.terms.slice(0,n).some(t=>t.term===focus))setFocus('')}}>前 {n}</button>)}</div></header>
      {terms.length ? <Chart height={80+terms.length*40} label="热门词样本量横向柱状图" onClick={v=>setFocus(String(v.name))} option={{
        ...chartBase, grid:{left:8,right:64,top:20,bottom:10,containLabel:true},
        xAxis:{type:'value',min:0,splitNumber:4,splitLine:{lineStyle:{type:'dashed',color:'#dfe6e4'}}},
        yAxis:{type:'category',inverse:true,data:terms.map(t=>t.term),axisTick:{show:false},axisLine:{show:false}},
        series:[{name:'标记齐全的记录数',type:'bar',barMaxWidth:19,itemStyle:{borderRadius:[0,5,5,0]},
          label:{show:true,position:'right',formatter:(v:{value:number})=>number(v.value)},
          data:terms.map(t=>({value:t.samples,itemStyle:{color:t.term===focus?'#15534f':'#408e83'}}))}]
      }}/> : <p>暂无标记齐全的检索词。</p>}
    </section>
    <section className="ann-chart"><header><div><h2>检索词标记比例</h2><p>以该检索词下两项标记齐全的记录为分母。</p></div></header>
      <Chart height={80+terms.length*40} label="热门词梗化率与恶意率分组柱状图" onClick={v=>setFocus(String(v.name))} option={{
        ...chartBase, color:['#488e84','#c17b56'],legend:{top:3,right:8},grid:{left:8,right:40,top:44,bottom:10,containLabel:true},
        tooltip:{...chartBase.tooltip,valueFormatter:(n:number)=>n+'%'},
        xAxis:{type:'value',min:0,max:100,interval:25,axisLabel:{formatter:'{value}%'},splitLine:{lineStyle:{type:'dashed',color:'#dfe6e4'}}},
        yAxis:{type:'category',inverse:true,data:terms.map(t=>t.term),axisTick:{show:false},axisLine:{show:false}},
        series:[{name:'梗化标记',indices:[2,3]},{name:'恶意标记',indices:[1,3]}].map(({name,indices})=>({
          name,type:'bar',barMaxWidth:9,itemStyle:{borderRadius:[0,3,3,0]},data:terms.map(t=>Number((100*(t.cells[indices[0]]+t.cells[indices[1]])/t.samples).toFixed(1)))
        }))
      }}/>
    </section>
    <section className="ann-chart"><header><div><h2>{selected ? selected.term+' · 表达倾向' : '全部样本 · 表达倾向'}</h2><p>{counts ? '条形长度表示记录数。' : '每组分别计算占比，条形总长度为 100%。'}</p></div>
    <div className="ann-switch" aria-label="图表单位">{['组内占比','记录数'].map((s,i)=><button key={s} aria-pressed={counts===Boolean(i)} onClick={()=>setCounts(Boolean(i))}>{s}</button>)}</div></header>
    <div className="ann-filter" role="group" aria-label="统计词条"><span>统计范围</span><button aria-pressed={!selected} onClick={() => setFocus('')}>全部样本</button>{terms.map(term => <button key={term.term} aria-pressed={focus === term.term} onClick={() => setFocus(term.term)}>{term.term}</button>)}</div>
    <Chart height={205} label="非梗化和梗化标记下的恶意标记分布" option={{
      ...chartBase,color:['#488e84','#c17b56'],legend:{right:8,top:4},grid:{top:48,left:8,right:22,bottom:8,containLabel:true},
      tooltip:{...chartBase.tooltip,valueFormatter:(n:number)=>counts?number(n)+' 条':n+'%'},
      xAxis:{type:'value',min:0,max:counts?undefined:100,axisLabel:{formatter:counts?'{value}':'{value}%'}},
      yAxis:{type:'category',inverse:true,data:groups.map(g=>g.name),axisLine:{show:false},axisTick:{show:false}},
      series:(['neutral','hostile'] as const).map((key,i)=>({name:i?'恶意标记':'非恶意标记',type:'bar',stack:'stance',barMaxWidth:24,
        data:groups.map(g=>counts?g[key]:Number((100*g[key]/(g.neutral+g.hostile||1)).toFixed(1)))}))
    }}/>
    </section></div>
  </section>
}
