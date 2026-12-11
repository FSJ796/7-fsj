/* 车辆档案：搜索、分页局部刷新、弹窗增改、异步删除 */
(function () {
    const wrap = document.getElementById('vehicleTableWrap');
    const modalEl = document.getElementById('vehicleModal');
    if (!modalEl) { return; }
    const modal = new bootstrap.Modal(modalEl);
    const form = document.getElementById('vehicleForm');
    const searchForm = document.getElementById('searchForm');
    const plateInput = form.querySelector('[name="plate_no"]');
    const PLATE_RE = /^[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼][A-Z][A-HJ-NP-Z0-9]{5,6}$/;

    function currentListUrl() {
        const keyword = (new FormData(searchForm).get('keyword') || '').toString().trim();
        return '/vehicles/table/?keyword=' + encodeURIComponent(keyword);
    }

    async function refreshTable(url) {
        const response = await fetch(url, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
        wrap.innerHTML = await response.text();
    }

    // 前端实时校验车牌格式
    plateInput.addEventListener('input', function () {
        const value = plateInput.value.trim().replace(/·/g, '').toUpperCase();
        plateInput.value = value;
        const tip = document.getElementById('plateTip');
        if (!value) {
            tip.className = 'form-text';
            tip.textContent = '支持蓝牌、新能源等中国车牌格式';
            plateInput.classList.remove('is-valid', 'is-invalid');
        } else if (PLATE_RE.test(value)) {
            tip.className = 'form-text text-success';
            tip.textContent = '车牌格式正确';
            plateInput.classList.add('is-valid');
            plateInput.classList.remove('is-invalid');
        } else {
            tip.className = 'form-text text-danger';
            tip.textContent = '车牌格式不正确，示例：京A12345 / 沪AD12345';
            plateInput.classList.add('is-invalid');
            plateInput.classList.remove('is-valid');
        }
    });

    document.getElementById('vehiclePhotoInput').addEventListener('change', function (event) {
        const file = event.target.files[0];
        const preview = document.getElementById('photoPreview');
        if (file) {
            preview.src = URL.createObjectURL(file);
            preview.classList.remove('d-none');
        } else {
            preview.classList.add('d-none');
        }
    });

    function openModal(data) {
        form.reset();
        clearFieldErrors(form);
        form.querySelector('[name="id"]').value = data && data.id ? data.id : '';
        document.getElementById('vehicleModalTitle').textContent = data && data.id ? '编辑车辆' : '新增车辆';
        const preview = document.getElementById('photoPreview');
        preview.classList.add('d-none');
        if (data) {
            form.querySelector('[name="plate_no"]').value = data.plate_no || '';
            form.querySelector('[name="owner"]').value = data.owner || '';
            form.querySelector('[name="phone"]').value = data.phone || '';
            form.querySelector('[name="car_type"]').value = data.car_type || '小型车';
            form.querySelector('[name="status"]').value = data.status || '正常';
            if (data.photo) {
                preview.src = data.photo;
                preview.classList.remove('d-none');
            }
        }
        plateInput.dispatchEvent(new Event('input'));
        modal.show();
    }

    document.getElementById('addVehicleBtn').addEventListener('click', function () { openModal(null); });

    wrap.addEventListener('click', async function (event) {
        const editBtn = event.target.closest('[data-edit]');
        const deleteBtn = event.target.closest('[data-delete]');
        const pageLink = event.target.closest('.page-link');

        if (editBtn) {
            const result = await api('/api/vehicles/' + editBtn.dataset.edit + '/', { method: 'GET' });
            if (result.status) { openModal(result.data); }
            return;
        }
        if (deleteBtn) {
            if (!confirm('确定删除车辆 ' + deleteBtn.dataset.plate + ' 吗？删除后不可恢复。')) { return; }
            const result = await api('/api/vehicles/delete/', {
                data: { id: deleteBtn.dataset.delete }
            });
            toast(result.status ? result.message || '删除成功' : result.error, result.status ? 'success' : 'danger');
            if (result.status) { refreshTable(currentListUrl()); }
            return;
        }
        if (pageLink && pageLink.getAttribute('href')) {
            event.preventDefault();
            const href = pageLink.getAttribute('href');
            refreshTable('/vehicles/table/' + href.substring(href.indexOf('?')));
        }
    });

    form.addEventListener('submit', async function (event) {
        event.preventDefault();
        clearFieldErrors(form);
        const button = document.getElementById('vehicleSubmitBtn');
        setLoading(button, true, '保存中...');
        const result = await api('/api/vehicles/save/', { formData: new FormData(form) });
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

    searchForm.addEventListener('submit', function (event) {
        event.preventDefault();
        refreshTable(currentListUrl());
    });

    document.getElementById('resetSearchBtn').addEventListener('click', function () {
        setTimeout(function () { refreshTable('/vehicles/table/'); }, 0);
    });
})();
