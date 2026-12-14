import { useState } from 'react'
import { BarChart3, Layers, MessagesSquare, ShieldAlert } from 'lucide-react'
import { useApi } from './api'
import { Chart, chartBase, EmptyState, ErrorState, Loading } from './ui'
import './annotations.css'

// Backend cell order: 2 * is_meme + is_malicious.
type Cells = [number, number, number, number]
type Term = { term: string; samples: number; cells: Cells }
type Summary = { total: number; cells: Cells; terms: Term[] }
const number = (n: number) => n.toLocaleString('zh-CN')
const rate = (n: number, base: number) => base ? Number((100 * n / base).toFixed(1)) : null
const percent = (n: number, base: number) => base ? `${rate(n,base)?.toFixed(1)}%` : '—'
const splitLine = { lineStyle: { type: 'dashed', color: '#dce4ed' } }
const percentageAxis = { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%' }, splitLine }
const percentageTooltip = { ...chartBase.tooltip, valueFormatter: (value: number | null) => value == null ? '无样本' : `${value}%` }
const legend = { top: 4, right: 6, selectedMode: false, itemWidth: 14, itemHeight: 9, textStyle: { color: '#415971' } }

export default function AnnotationPage({ revision }: { revision: number }) {
  const [limit, setLimit] = useState(5)
  const [focus, setFocus] = useState('')
  const [counts, setCounts] = useState(false)
  const [retry, setRetry] = useState(0)
  const { data, error } = useApi<Summary>('/annotations', revision + retry)
  if (error) return <ErrorState message={error} retry={() => setRetry(n => n+1)} />
  if (!data) return <Loading text="正在读取标注结果" />
  if (!data.total) return <EmptyState title="暂无语料" message="当前语料库中还没有可统计的记录。" />
  const [a,b,c,d] = data.cells
  const total = a+b+c+d
  if (!total) return <EmptyState title="暂无标记齐全的记录" message={`现有 ${number(data.total)} 条语料，尚无同时包含梗化和恶意标记的记录。`} />

  const terms = data.terms.filter(t => t.samples > 0).slice(0, limit)
  const selected = terms.find(t => t.term === focus)
  const [normal,normalHostile,meme,memeHostile] = selected?.cells ?? data.cells
  const groups = [
    { name:'非梗化标记', neutral:normal, hostile:normalHostile },
    { name:'梗化标记', neutral:meme, hostile:memeHostile },
  ]
  const termAxis = {
    type:'category', inverse:true, data:terms.map(t => t.term), axisTick:{show:false}, axisLine:{show:false},
    axisLabel:{interval:0, width:78, overflow:'truncate', color:'#344d68'},
  }
  const chooseTerm = (v: Record<string,unknown>) => setFocus(String(v.name))
  const chooseLimit = (n: number) => {
    setLimit(n)
    if (!data.terms.slice(0,n).some(t => t.term === focus)) setFocus('')
  }
  return <section className="ann">
    <p className="ann-source">仅统计梗化和恶意两项标记齐全的记录。同一条记录可以同时有这两种标记。</p>
    <div className="ann-summary">
      <article><span><Layers size={17}/>已有标记记录</span><strong>{number(total)}</strong><small>覆盖全部 {number(data.total)} 条语料的 {percent(total,data.total)}</small></article>
      <article><span><MessagesSquare size={17}/>梗化标记占比</span><strong>{percent(c+d,total)}</strong><small>{number(c+d)} 条记录</small></article>
      <article><span><ShieldAlert size={17}/>恶意标记占比</span><strong>{percent(b+d,total)}</strong><small>{number(b+d)} 条记录</small></article>
    </div>
    <div className="ann-layout">
      {terms.length ? <>
        <section className="ann-chart ann-rank">
          <header>
            <h2><BarChart3 size={19}/>检索词样本量</h2>
            <div className="ann-switch" role="group" aria-label="显示名次">
              {[5,10].map(n => <button key={n} aria-pressed={limit === n} onClick={() => chooseLimit(n)}>前 {n}</button>)}
            </div>
          </header>
          <p>按标记齐全的记录数排序。点击条形查看下方表达倾向。</p>
          <Chart height={80+terms.length*40} label="热门词样本量横向柱状图" onClick={chooseTerm} option={{
            ...chartBase, grid:{left:4,right:58,top:36,bottom:10,containLabel:true},
            xAxis:{type:'value', min:0, minInterval:1, splitNumber:3, splitLine}, yAxis:termAxis,
            series:[{name:'标记齐全的记录数',type:'bar',barMaxWidth:18,itemStyle:{borderRadius:[0,4,4,0]},
              label:{show:true,position:'right',color:'#344d68',formatter:(v:{value:number})=>number(v.value)},
              data:terms.map(t => ({value:t.samples,itemStyle:{color:t === selected ? '#174d85' : '#5589be'}}))}]
          }}/>
        </section>
        <section className="ann-chart">
          <header><h2>检索词标记比例</h2></header>
          <p>两项占比均以该词下标记齐全的记录数为分母。</p>
          <Chart height={80+terms.length*40} label="热门词梗化率与恶意率分组柱状图" onClick={chooseTerm} option={{
            ...chartBase, color:['#3577b9','#748398'], legend, grid:{left:4,right:25,top:36,bottom:10,containLabel:true},
            tooltip:percentageTooltip, xAxis:percentageAxis, yAxis:termAxis,
            series:[{name:'梗化标记',indices:[2,3]},{name:'恶意标记',indices:[1,3]}].map(({name,indices}) => ({
              name,type:'bar',barMaxWidth:10,itemStyle:{borderRadius:[0,3,3,0]},
              data:terms.map(t => rate(t.cells[indices[0]]+t.cells[indices[1]],t.samples))
            }))
          }}/>
        </section>
      </> : <p role="status">暂无标记齐全的检索词。以下按全部样本统计。</p>}
      <section className="ann-chart ann-distribution">
        <header>
          <h2 aria-live="polite">{selected?.term ?? '全部样本'} · 表达倾向</h2>
          <div className="ann-switch" role="group" aria-label="图表单位">
            {['组内占比','记录数'].map((s,i) => <button key={s} aria-pressed={counts === Boolean(i)} onClick={() => setCounts(Boolean(i))}>{s}</button>)}
          </div>
        </header>
        <p>{counts ? '条形长度表示记录数。' : '分别在非梗化、梗化两组内计算占比。'}</p>
        {terms.length > 0 && <div className="ann-filter" role="group" aria-label="统计词条">
          <span>统计范围</span><button aria-pressed={!selected} onClick={() => setFocus('')}>全部样本</button>
          {terms.map(t => <button key={t.term} aria-pressed={selected === t} onClick={() => setFocus(t.term)}>{t.term}</button>)}
        </div>}
        {selected && <p>共 {number(selected.samples)} 条 · 梗化标记 {percent(meme+memeHostile,selected.samples)} · 恶意标记 {percent(normalHostile+memeHostile,selected.samples)}</p>}
        <Chart height={185} label="非梗化和梗化标记下的恶意标记分布" option={{
          ...chartBase,color:['#a5c7e8','#345f90'],legend,grid:{top:38,left:4,right:24,bottom:6,containLabel:true},
          tooltip:counts ? {...chartBase.tooltip,valueFormatter:(n:number)=>`${number(n)} 条`} : percentageTooltip,
          xAxis:counts ? {type:'value',min:0,minInterval:1,splitNumber:4,splitLine} : percentageAxis,
          yAxis:{type:'category',inverse:true,data:groups.map(g=>g.name),axisLine:{show:false},axisTick:{show:false}},
          series:(['neutral','hostile'] as const).map((key,i) => ({name:i?'恶意标记':'非恶意标记',type:'bar',stack:'stance',barMaxWidth:24,
            data:groups.map(g => counts ? g[key] : rate(g[key],g.neutral+g.hostile))}))
        }}/>
        <div className="ann-values" aria-live="polite">
          {groups.map(g => <p key={g.name}>{g.name} · {g.neutral+g.hostile === 0 ? '无样本' : `共 ${number(g.neutral+g.hostile)} 条，恶意标记 ${number(g.hostile)} 条（${percent(g.hostile,g.neutral+g.hostile)}）`}</p>)}
        </div>
      </section>
    </div>
  </section>
}
