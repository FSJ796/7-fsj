/* 数据看板：ECharts 本地渲染 */
(function () {
    const incomeChart = echarts.init(document.getElementById('incomeChart'));
    const carTypeChart = echarts.init(document.getElementById('carTypeChart'));
    const hourChart = echarts.init(document.getElementById('hourChart'));
    let chartData = null;

    const axisStyle = {
        axisLine: { lineStyle: { color: '#dfe5ee' } },
        axisLabel: { color: '#6b7785' },
        splitLine: { lineStyle: { color: '#eef1f6' } }
    };

    function renderCharts(data) {
        const trend = data.income_trend || [];
        incomeChart.setOption({
            tooltip: { trigger: 'axis', valueFormatter: function (v) { return v + ' 元'; } },
            grid: { left: 50, right: 24, top: 40, bottom: 40 },
            xAxis: { type: 'category', data: trend.map(function (i) { return i.date; }), ...axisStyle },
            yAxis: { type: 'value', name: '元', ...axisStyle },
            series: [{
                name: '收入',
                type: 'line',
                smooth: true,
                symbolSize: 7,
                data: trend.map(function (i) { return i.value; }),
                itemStyle: { color: '#1f6feb' },
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(31,111,235,.28)' },
                        { offset: 1, color: 'rgba(31,111,235,.02)' }
                    ])
                },
                label: { show: true, position: 'top', color: '#1f6feb', formatter: '{c}' }
            }]
        }, true);

        const carData = data.car_type && data.car_type.length
            ? data.car_type : [{ name: '暂无数据', value: 0 }];
        carTypeChart.setOption({
            tooltip: { trigger: 'item', formatter: '{b}：{c} 辆（{d}%）' },
            legend: { bottom: 0, textStyle: { color: '#6b7785' } },
            color: ['#1f6feb', '#2fa86a', '#f0ad4e', '#6f42c1', '#e05252'],
            series: [{
                type: 'pie',
                radius: ['42%', '68%'],
                center: ['50%', '45%'],
                avoidLabelOverlap: true,
                itemStyle: { borderColor: '#fff', borderWidth: 2 },
                label: { formatter: '{b}\n{c} 辆' },
                data: carData
            }]
        }, true);

        const hours = data.hour_distribution || [];
        hourChart.setOption({
            tooltip: { trigger: 'axis', formatter: '{b} 时：{c} 辆' },
            grid: { left: 50, right: 24, top: 30, bottom: 40 },
            xAxis: {
                type: 'category',
                data: hours.map(function (_, index) { return index + '时'; }),
                ...axisStyle
            },
            yAxis: { type: 'value', name: '辆', ...axisStyle },
            series: [{
                type: 'bar',
                barWidth: '55%',
                data: hours,
                itemStyle: {
                    borderRadius: [4, 4, 0, 0],
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: '#4aa3f0' },
                        { offset: 1, color: '#1f6feb' }
                    ])
                }
            }]
        }, true);
    }

    function renderMetrics(metrics) {
        Object.keys(metrics).forEach(function (key) {
            const el = document.querySelector('[data-metric="' + key + '"]');
            if (el) { el.textContent = metrics[key]; }
        });
    }

    async function load() {
        const result = await api('/api/dashboard/', { method: 'GET' });
        if (!result.status) {
            toast(result.error || '看板数据加载失败', 'danger');
            return;
        }
        chartData = result.data;
        renderMetrics(result.data.metrics);
        renderCharts(result.data);
        document.getElementById('updatedAt').textContent = '数据更新时间：' + result.data.updated_at;
    }

    document.getElementById('refreshBtn').addEventListener('click', function () {
        load();
        toast('数据已刷新');
    });

    window.addEventListener('resize', function () {
        incomeChart.resize();
        carTypeChart.resize();
        hourChart.resize();
    });

    load();
    setInterval(load, 60000);
})();
