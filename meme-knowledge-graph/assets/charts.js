(function () {
  'use strict';
  var data = window.MEME_DATA;
  var records = data.records;
  var byId = Object.fromEntries(records.map(function (r) { return [r.id, r]; }));
  var style = getComputedStyle(document.documentElement);
  function css(name) { return style.getPropertyValue(name).trim(); }
  var colors = {
    ink: css('--ink'), muted: css('--muted'), rule: css('--rule'), bg2: css('--bg2'),
    accent: css('--accent'), accent2: css('--accent2'), accent3: css('--accent3'),
    meme: css('--graph-meme'), source: css('--graph-source'), mechanism: css('--graph-mechanism'),
    semantic: css('--graph-semantic'), form: css('--graph-form'), year: css('--graph-year')
  };
  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>'"]/g, function (ch) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'}[ch];
    });
  }
  function pct(n) { return (n / records.length * 100).toFixed(1) + '%'; }
  function entries(key) {
    return Object.entries(data.stats[key]).sort(function (a, b) { return b[1] - a[1]; });
  }
  function addOptions(id, values) {
    var select = document.getElementById(id);
    values.forEach(function (value) {
      var option = document.createElement('option');
      option.value = value;
      option.textContent = value;
      select.appendChild(option);
    });
  }

  document.getElementById('metric-total').textContent = data.meta.total;
  document.getElementById('metric-unique').textContent = data.meta.uniqueNames;
  document.getElementById('metric-years').textContent = data.meta.yearMin + '–' + data.meta.yearMax;
  document.getElementById('insight-short').textContent = data.stats.forms['短词（1–2字）'] + ' 条 · ' + pct(data.stats.forms['短词（1–2字）']);
  document.getElementById('insight-emotion').textContent = data.stats.mechanisms['情绪态度化'] + ' 条 · ' + pct(data.stats.mechanisms['情绪态度化']);
  document.getElementById('insight-identity').textContent = data.stats.mechanisms['身份标签化'] + ' 条 · ' + pct(data.stats.mechanisms['身份标签化']);

  addOptions('source-filter', entries('source').map(function (d) { return d[0]; }));
  addOptions('mechanism-filter', entries('mechanisms').map(function (d) { return d[0]; }));
  addOptions('year-filter', Object.keys(data.stats.years).sort(function (a, b) { return Number(b) - Number(a); }));

  function barChart(id, sourceEntries, color) {
    var sorted = sourceEntries.slice().sort(function (a, b) { return a[1] - b[1]; });
    var chart = echarts.init(document.getElementById(id), null, {renderer: 'svg'});
    chart.setOption({
      animation: false,
      textStyle: {fontFamily: css('--font')},
      tooltip: {
        appendToBody: true,
        trigger: 'axis',
        axisPointer: {type: 'shadow'},
        formatter: function (params) {
          var p = params[0];
          return '<strong>' + esc(p.name) + '</strong><br>' + p.value + ' 条 · ' + pct(p.value);
        }
      },
      grid: {left: 18, right: 52, top: 24, bottom: 18, containLabel: true},
      xAxis: {
        type: 'value',
        splitLine: {lineStyle: {color: colors.rule}},
        axisLabel: {color: colors.muted},
        axisLine: {show: false},
        axisTick: {show: false}
      },
      yAxis: {
        type: 'category',
        data: sorted.map(function (d) { return d[0]; }),
        axisLabel: {color: colors.ink, width: 126, overflow: 'truncate', fontSize: 12},
        axisLine: {show: false},
        axisTick: {show: false}
      },
      series: [{
        type: 'bar',
        data: sorted.map(function (d) { return d[1]; }),
        barMaxWidth: 22,
        itemStyle: {color: color, borderRadius: [0, 5, 5, 0]},
        label: {show: true, position: 'right', color: colors.muted, fontFamily: css('--font-mono'), formatter: '{c}'},
        emphasis: {itemStyle: {color: colors.accent2}}
      }]
    });
    window.addEventListener('resize', function () { chart.resize(); });
    return chart;
  }

  barChart('chart-mechanisms', entries('mechanisms'), colors.mechanism);
  barChart('chart-forms', entries('forms'), colors.form);
  barChart('chart-semantic', entries('semantic'), colors.semantic);

  var graph = echarts.init(document.getElementById('chart-graph'), null, {renderer: 'canvas'});
  var currentEdges = [];
  var currentNodes = [];
  var categories = [
    {name: '网络梗', itemStyle: {color: colors.meme}},
    {name: '来源场景', itemStyle: {color: colors.source}},
    {name: '传播机制', itemStyle: {color: colors.mechanism}},
    {name: '语义变化', itemStyle: {color: colors.semantic}},
    {name: '词形特征', itemStyle: {color: colors.form}},
    {name: '年份', itemStyle: {color: colors.year}}
  ];
  var dimension = {
    source: {category: 1, relation: '源自', label: '来源场景'},
    mechanisms: {category: 2, relation: '通过', label: '传播机制'},
    semantic: {category: 3, relation: '发生', label: '语义变化'},
    forms: {category: 4, relation: '具有词形', label: '词形特征'},
    years: {category: 5, relation: '时间涉及', label: '年份'}
  };

  function selectedDimensions() {
    return Array.from(document.querySelectorAll('.dimension-bar input:checked')).map(function (el) { return el.value; });
  }
  function filteredRecords() {
    var q = document.getElementById('search').value.trim().toLowerCase();
    var source = document.getElementById('source-filter').value;
    var mechanism = document.getElementById('mechanism-filter').value;
    var year = document.getElementById('year-filter').value;
    return records.filter(function (r) {
      var haystack = [r.name, r.cause, r.original, r.current, r.source, r.semantic].concat(r.mechanisms, r.forms).join(' ').toLowerCase();
      return (!q || haystack.indexOf(q) >= 0) &&
        (!source || r.source === source) &&
        (!mechanism || r.mechanisms.indexOf(mechanism) >= 0) &&
        (!year || r.years.map(String).indexOf(year) >= 0);
    });
  }
  function attrValues(r, key) {
    if (key === 'years') { return r.years.map(String); }
    if (key === 'mechanisms' || key === 'forms') { return r[key]; }
    return [r[key]];
  }
  function buildGraph() {
    var filtered = filteredRecords();
    var dims = selectedDimensions();
    var nodes = filtered.map(function (r) {
      return {
        id: 'MEME_' + r.id, name: r.name, recordId: r.id, category: 0, symbolSize: 10,
        label: {show: false}, value: r.source
      };
    });
    var nodeIds = new Set(nodes.map(function (n) { return n.id; }));
    var edges = [];
    var degree = {};
    filtered.forEach(function (r) {
      dims.forEach(function (key) {
        attrValues(r, key).forEach(function (value) {
          var attrId = key + ':' + value;
          if (!nodeIds.has(attrId)) {
            nodeIds.add(attrId);
            nodes.push({
              id: attrId, name: String(value), category: dimension[key].category, dimensionKey: key,
              symbolSize: 20, label: {show: true, fontSize: 11, fontWeight: 700}
            });
          }
          edges.push({source: 'MEME_' + r.id, target: attrId, relation: dimension[key].relation, recordId: r.id});
          degree[attrId] = (degree[attrId] || 0) + 1;
        });
      });
    });
    nodes.forEach(function (n) {
      if (n.dimensionKey) {
        n.symbolSize = Math.min(38, 17 + Math.sqrt(degree[n.id] || 1) * 2.2);
        n.value = degree[n.id] || 0;
      }
    });
    currentEdges = edges;
    currentNodes = nodes;
    graph.setOption({
      animation: false,
      textStyle: {fontFamily: css('--font')},
      title: {
        show: filtered.length === 0, text: '没有匹配记录', subtext: '请放宽搜索或筛选条件',
        left: 'center', top: 'center', textStyle: {color: colors.ink}, subtextStyle: {color: colors.muted}
      },
      tooltip: {
        appendToBody: true,
        formatter: function (p) {
          if (p.dataType !== 'node') { return esc(p.data.relation || ''); }
          if (p.data.recordId) {
            var r = byId[p.data.recordId];
            return '<strong>' + esc(r.name) + '</strong><br>' + esc(r.source) + '<br>' + esc(r.semantic);
          }
          return '<strong>' + esc(p.name) + '</strong><br>' + (p.value || 0) + ' 条关联记录';
        }
      },
      legend: {
        bottom: 8, left: 'center', itemWidth: 10, itemHeight: 10,
        textStyle: {color: colors.muted, fontSize: 11}, data: categories.map(function (c) { return c.name; })
      },
      series: [{
        type: 'graph', layout: 'force', data: nodes, links: edges, categories: categories,
        roam: true, draggable: true, focusNodeAdjacency: true,
        top: 20, bottom: 50, left: 12, right: 12,
        force: {repulsion: 85, edgeLength: [35, 92], gravity: 0.07, friction: 0.18, layoutAnimation: true},
        label: {position: 'right', color: colors.ink},
        lineStyle: {color: colors.rule, width: 1, opacity: 0.34, curveness: 0.06},
        emphasis: {focus: 'adjacency', label: {show: true, fontSize: 12, fontWeight: 700}, lineStyle: {color: colors.accent, opacity: 0.75, width: 1.6}},
        blur: {itemStyle: {opacity: 0.15}, lineStyle: {opacity: 0.05}},
        scaleLimit: {min: 0.35, max: 4}
      }]
    }, true);
    document.getElementById('filter-status').textContent = '当前显示 ' + filtered.length + ' / ' + records.length + ' 条 · ' + nodes.length + ' 个节点 · ' + edges.length + ' 条关系';
    if (filtered.length === 1) { showRecord(filtered[0].id); }
  }

  function tagList(values) {
    return values.map(function (v) { return '<span class="tag">' + esc(v) + '</span>'; }).join('');
  }
  function showRecord(id) {
    var r = byId[id];
    if (!r) { return; }
    var html = '<div class="detail-kicker">' + esc(r.id) + ' · 批次 ' + r.batch + ' / 序号 ' + r.seq + '</div>' +
      '<h3>' + esc(r.name) + '</h3>' +
      '<div class="tags">' + tagList([r.source, r.semantic].concat(r.mechanisms)) + '</div>' +
      (r.duplicate ? '<p class="detail-empty">此名称在表中有多条记录，本节点对应当前记录 ID。</p>' : '') +
      '<div class="detail-block"><h4>时间记录</h4><p>' + esc(r.time || '待核实') + '</p></div>' +
      '<div class="detail-block"><h4>成因</h4><p>' + esc(r.cause) + '</p></div>' +
      '<div class="detail-block"><h4>原意</h4><p>' + esc(r.original) + '</p></div>' +
      '<div class="detail-block"><h4>现意</h4><p>' + esc(r.current) + '</p></div>' +
      '<div class="detail-block"><h4>词形特征</h4><div class="tags">' + tagList(r.forms) + '</div></div>' +
      '<div class="detail-block"><h4>编码说明</h4><p>类别由关键词规则生成，原表文字完整保留，便于人工复核。</p></div>';
    document.getElementById('detail-content').innerHTML = html;
  }
  function showCategory(node) {
    var ids = [];
    currentEdges.forEach(function (e) {
      if (e.target === node.id && ids.indexOf(e.recordId) < 0) { ids.push(e.recordId); }
    });
    var list = ids.map(function (id) {
      return '<li><button type="button" data-record="' + id + '">' + esc(byId[id].name) + ' <span class="detail-empty">' + id + '</span></button></li>';
    }).join('');
    document.getElementById('detail-content').innerHTML = '<div class="detail-kicker">' + esc(dimension[node.dimensionKey].label) + '</div>' +
      '<h3>' + esc(node.name) + '</h3><p class="detail-empty">当前筛选下有 ' + ids.length + ' 条关联记录。点击名称查看详情。</p>' +
      '<ul class="record-list">' + list + '</ul>';
    document.querySelectorAll('[data-record]').forEach(function (button) {
      button.addEventListener('click', function () { showRecord(button.getAttribute('data-record')); });
    });
  }
  graph.on('click', function (p) {
    if (p.dataType !== 'node') { return; }
    if (p.data.recordId) { showRecord(p.data.recordId); } else { showCategory(p.data); }
  });
  graph.on('dblclick', function (p) {
    if (p.dataType === 'node' && p.data.recordId) { showRecord(p.data.recordId); }
  });
  window.addEventListener('resize', function () { graph.resize(); });

  var timer;
  document.getElementById('search').addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(buildGraph, 120);
  });
  ['source-filter', 'mechanism-filter', 'year-filter'].forEach(function (id) {
    document.getElementById(id).addEventListener('change', buildGraph);
  });
  document.querySelectorAll('.dimension-bar input').forEach(function (el) { el.addEventListener('change', buildGraph); });
  document.getElementById('reset').addEventListener('click', function () {
    document.getElementById('search').value = '';
    ['source-filter', 'mechanism-filter', 'year-filter'].forEach(function (id) { document.getElementById(id).value = ''; });
    document.querySelectorAll('.dimension-bar input').forEach(function (el) {
      el.checked = ['source', 'mechanisms', 'semantic'].indexOf(el.value) >= 0;
    });
    buildGraph();
  });
  buildGraph();
})();
