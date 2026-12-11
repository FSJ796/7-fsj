/* 月卡管理：搜索、分页局部刷新、弹窗增改、异步删除、Excel 导入 */
(function () {
    const wrap = document.getElementById('cardTableWrap');
    const modalEl = document.getElementById('cardModal');
    if (!modalEl) { return; }
    const modal = new bootstrap.Modal(modalEl);
    const importModal = new bootstrap.Modal(document.getElementById('importModal'));
    const form = document.getElementById('cardForm');
    const searchForm = document.getElementById('searchForm');

    function currentListUrl() {
        const data = new FormData(searchForm);
        return '/cards/table/?keyword=' + encodeURIComponent(data.get('keyword') || '')
            + '&status=' + encodeURIComponent(data.get('status') || '');
    }

    async function refreshTable(url) {
        const response = await fetch(url, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
        wrap.innerHTML = await response.text();
    }

    function openModal(data) {
        form.reset();
        clearFieldErrors(form);
        form.querySelector('[name="id"]').value = data && data.id ? data.id : '';
        document.getElementById('cardModalTitle').textContent = data && data.id ? '编辑月卡' : '新增月卡';
        if (data) {
            form.querySelector('[name="vehicle"]').value = data.vehicle || '';
            form.querySelector('[name="start_date"]').value = data.start_date || '';
            form.querySelector('[name="end_date"]').value = data.end_date || '';
            form.querySelector('[name="amount"]').value = data.amount || '0';
            form.querySelector('[name="status"]').value = data.status || '生效中';
            form.querySelector('[name="remark"]').value = data.remark || '';
        }
        modal.show();
    }

    document.getElementById('addCardBtn').addEventListener('click', function () { openModal(null); });
    document.getElementById('importCardBtn').addEventListener('click', function () {
        document.getElementById('importResult').innerHTML = '';
        document.getElementById('importForm').reset();
        importModal.show();
    });

    wrap.addEventListener('click', async function (event) {
        const editBtn = event.target.closest('[data-edit]');
        const deleteBtn = event.target.closest('[data-delete]');
        const pageLink = event.target.closest('.page-link');

        if (editBtn) {
            const result = await api('/api/cards/' + editBtn.dataset.edit + '/', { method: 'GET' });
            if (result.status) { openModal(result.data); }
            return;
        }
        if (deleteBtn) {
            if (!confirm('确定删除 ' + deleteBtn.dataset.plate + ' 的这条月卡吗？')) { return; }
            const result = await api('/api/cards/delete/', { data: { id: deleteBtn.dataset.delete } });
            toast(result.status ? '删除成功' : result.error, result.status ? 'success' : 'danger');
            if (result.status) { refreshTable(currentListUrl()); }
            return;
        }
        if (pageLink && pageLink.getAttribute('href')) {
            event.preventDefault();
            const href = pageLink.getAttribute('href');
            refreshTable('/cards/table/' + href.substring(href.indexOf('?')));
        }
    });

    form.addEventListener('submit', async function (event) {
        event.preventDefault();
        clearFieldErrors(form);
        const button = document.getElementById('cardSubmitBtn');
        setLoading(button, true, '保存中...');
        const result = await api('/api/cards/save/', { formData: new FormData(form) });
        setLoading(button, false);
        if (!result.status) {
            showFieldErrors(form, result.errors);
            toast(result.error || '保存失败', 'danger');
            return;
        }
        modal.hide();
        toast(result.message || '保存成功');
        refreshTable(currentListUrl());
    });

    document.getElementById('importForm').addEventListener('submit', async function (event) {
        event.preventDefault();
        const button = document.getElementById('importSubmitBtn');
        setLoading(button, true, '导入中...');
        const result = await api('/api/cards/import/', { formData: new FormData(event.currentTarget) });
        setLoading(button, false);
        const box = document.getElementById('importResult');
        if (!result.status) {
            box.innerHTML = '<div class="alert alert-danger mb-0">' + escapeHtml(result.error) + '</div>';
            toast(result.error, 'danger');
            return;
        }
        const data = result.data;
        let html = '<div class="alert alert-success">成功 ' + data.success + ' 条，跳过 ' + data.skipped
            + ' 条（已有有效月卡），失败 ' + data.failed + ' 条。</div>';
        if (data.errors && data.errors.length) {
            html += '<div class="alert alert-warning mb-0"><div class="fw-semibold mb-1">部分行未导入：</div>'
                + data.errors.map(function (item) { return '<div class="small">' + escapeHtml(item) + '</div>'; }).join('')
                + '</div>';
        }
        box.innerHTML = html;
        toast(result.message);
        refreshTable(currentListUrl());
    });

    searchForm.addEventListener('submit', function (event) {
        event.preventDefault();
        refreshTable(currentListUrl());
    });
    document.getElementById('resetSearchBtn').addEventListener('click', function () {
        setTimeout(function () { refreshTable('/cards/table/'); }, 0);
    });
})();
