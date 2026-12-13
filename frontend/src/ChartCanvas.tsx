import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { LineChart, BarChart, PieChart, GraphChart } from 'echarts/charts'
import { TooltipComponent, GridComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([LineChart, BarChart, PieChart, GraphChart, TooltipComponent, GridComponent, LegendComponent, CanvasRenderer])

export type ChartProps = { option: echarts.EChartsCoreOption; height?: number; label: string; onClick?: (value: Record<string, unknown>) => void }

export default function ChartCanvas({ option, height = 200, label, onClick }: ChartProps) {
  const element = useRef<HTMLDivElement>(null)
  const instance = useRef<echarts.ECharts | null>(null)
  useEffect(() => {
    if (!element.current) return
    const chart = echarts.init(element.current, undefined, { renderer: 'canvas' }); instance.current = chart
    const observer = new ResizeObserver(() => chart.resize()); observer.observe(element.current)
    return () => { observer.disconnect(); chart.dispose(); instance.current = null }
  }, [])
  useEffect(() => { instance.current?.setOption(option, true) }, [option])
  useEffect(() => { if (!onClick) return; instance.current?.on('click', onClick); return () => { instance.current?.off('click', onClick) } }, [onClick])
  return <div ref={element} className="chart" style={{ height }} role="img" aria-label={label} />
}
