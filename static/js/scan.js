/* 车辆进场 / 出场：摄像头抓拍、Ajax 识别、人工确认与计费结果展示 */
(function () {
    const config = window.SCAN_CONFIG || { mode: 'entry', threshold: 0.75 };
    const apiUrl = config.mode === 'entry' ? '/api/parking/entry/' : '/api/parking/exit/';

    const video = document.getElementById('camera');
    const snapshot = document.getElementById('snapshot');
    const placeholder = document.getElementById('cameraPlaceholder');
    const canvas = document.getElementById('captureCanvas');
    const startBtn = document.getElementById('startCameraBtn');
    const captureBtn = document.getElementById('captureBtn');
    const stopBtn = document.getElementById('stopCameraBtn');
    const uploadInput = document.getElementById('uploadInput');
    const manualCard = document.getElementById('manualCard');
    const manualForm = document.getElementById('manualForm');
    const manualTitle = document.getElementById('manualCardTitle');
    const entryTimeGroup = document.getElementById('entryTimeGroup');
    const resultPanel = document.getElementById('resultPanel');
    let stream = null;
    let tempImage = '';

    function setCameraState(running) {
        startBtn.disabled = running;
        captureBtn.disabled = !running;
        stopBtn.disabled = !running;
        video.classList.toggle('d-none', !running);
        if (running) {
            placeholder.classList.add('d-none');
            snapshot.classList.add('d-none');
        } else {
            placeholder.classList.remove('d-none');
        }
    }

    async function startCamera() {
        try {
            stream = await navigator.mediaDevices.getUserMedia({
                video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'environment' },
                audio: false
            });
            video.srcObject = stream;
            setCameraState(true);
        } catch (error) {
            toast('无法访问摄像头：' + error.message + '（请使用 127.0.0.1 并通过浏览器授权）', 'danger');
        }
    }

    function stopCamera() {
        if (stream) {
            stream.getTracks().forEach(function (track) { track.stop(); });
            stream = null;
        }
        setCameraState(false);
    }

    function showSnapshot(file) {
        snapshot.src = URL.createObjectURL(file);
        snapshot.classList.remove('d-none');
        video.classList.add('d-none');
        placeholder.classList.add('d-none');
    }

    async function submitForm(formData) {
        const result = await api(apiUrl, { formData: formData });
        handleResult(result);
    }

    function capture() {
        if (!stream) { return; }
        canvas.width = video.videoWidth || 1280;
        canvas.height = video.videoHeight || 720;
        canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(function (blob) {
            if (!blob) { return; }
            const file = new File([blob], 'capture.jpg', { type: 'image/jpeg' });
            showSnapshot(file);
            const formData = new FormData();
            formData.append('image', file);
            submitForm(formData);
        }, 'image/jpeg', 0.92);
    }

    function openManual(title, plate, showEntryTime) {
        manualTitle.textContent = title || '人工录入车牌';
        manualCard.classList.remove('d-none');
        manualForm.querySelector('[name="plate"]').value = plate || '';
        manualForm.querySelector('[name="temp_image"]').value = tempImage;
        manualForm.querySelector('[name="entry_time"]').value = '';
        entryTimeGroup.classList.toggle('d-none', !showEntryTime);
        manualForm.querySelector('[name="plate"]').focus();
    }

    function closeManual() {
        manualCard.classList.add('d-none');
        clearFieldErrors(manualForm);
    }

    function badge(status) {
        return '<span class="badge status-badge status-' + status + '">' + status + '</span>';
    }

    function renderResult(data) {
        const rows = [];
        rows.push('<div class="d-flex justify-content-between align-items-center mb-3">'
            + '<div><div class="text-muted small">车牌号</div>'
            + '<div class="fs-3 fw-bold">' + escapeHtml(data.plate || '-') + '</div></div>'
            + (data.status ? badge(data.status) : '')
            + '</div>');

        rows.push('<div class="mb-2 small text-muted">识别置信度 '
            + Math.round((data.confidence || 0) * 100) + '% · 耗时 ' + (data.elapsed_ms || 0)
            + ' ms · 来源：' + escapeHtml(data.source || '识别') + '</div>');

        if (data.image_url) {
            rows.push('<img src="' + escapeHtml(data.image_url) + '" class="detail-photo mb-3" alt="抓拍图">');
        }

        if (data.action === 'entry') {
            rows.push('<div class="alert alert-success mb-2">进场成功，入场时间：' + escapeHtml(data.entry_time) + '</div>');
            if (data.total_spaces) {
                rows.push('<div class="small text-muted">当前在场 ' + data.occupied + ' / ' + data.total_spaces + ' 辆</div>');
            }
        } else if (data.action === 'duplicate') {
            rows.push('<div class="alert alert-warning mb-2">该车牌已有在场记录（' + escapeHtml(data.entry_time)
                + ' 入场），本次已记为“重复入场”异常。</div>');
        } else if (data.action === 'lot_full') {
            rows.push('<div class="alert alert-danger mb-2">车位已满，拒绝入场，已记录异常。</div>');
        } else if (data.action === 'exit') {
            rows.push('<div class="table-responsive"><table class="table table-sm">'
                + '<tr><th class="text-muted fw-normal" style="width:90px;">入场时间</th><td>' + escapeHtml(data.entry_time) + '</td></tr>'
                + '<tr><th class="text-muted fw-normal">出场时间</th><td>' + escapeHtml(data.exit_time) + '</td></tr>'
                + '<tr><th class="text-muted fw-normal">停车时长</th><td>' + escapeHtml(data.duration_text) + '</td></tr>'
                + '<tr><th class="text-muted fw-normal">应收金额</th><td class="fs-5 fw-bold text-danger">¥ ' + escapeHtml(data.amount) + '</td></tr>'
                + '</table></div>');
            rows.push('<div class="alert alert-light border small mb-0">' + escapeHtml(data.billing_detail) + '</div>');
        } else if (data.action === 'no_entry') {
            rows.push('<div class="alert alert-warning mb-0">该车牌没有入场记录，请补录入场时间后结算。</div>');
        }
        resultPanel.innerHTML = rows.join('');
    }

    function handleResult(result) {
        const data = result.data || {};
        tempImage = data.temp_image || '';

        if (data.need_confirm) {
            toast(result.message || '请人工确认车牌', 'warning');
            renderResult(data);
            openManual('识别置信度低，请人工确认车牌', data.plate, false);
            return;
        }
        if (data.need_manual) {
            toast(result.error || '未识别到车牌，请人工录入', 'warning');
            renderResult(data);
            openManual('未识别到车牌，请人工录入', '', false);
            return;
        }
        if (data.need_entry_time) {
            renderResult(data);
            openManual('未找到入场记录，补录入场时间', data.plate, true);
            return;
        }
        if (!result.status) {
            toast(result.error || '操作失败', 'danger');
            if (data.plate) { renderResult(data); }
            return;
        }
        closeManual();
        renderResult(data);
        toast(result.message || '操作成功');
        tempImage = '';
        setTimeout(loadLotInfo, 300);
    }

    async function loadLotInfo() {
        const result = await api('/api/dashboard/', { method: 'GET' });
        if (!result.status) { return; }
        const metrics = result.data.metrics;
        const badgeEl = document.getElementById('lotBadge');
        if (badgeEl) {
            badgeEl.textContent = '车位：' + metrics.in_count + ' / ' + metrics.total_spaces;
        }
    }

    startBtn.addEventListener('click', startCamera);
    stopBtn.addEventListener('click', function () { stopCamera(); });
    captureBtn.addEventListener('click', capture);

    uploadInput.addEventListener('change', function (event) {
        const file = event.target.files[0];
        if (!file) { return; }
        showSnapshot(file);
        const formData = new FormData();
        formData.append('image', file);
        submitForm(formData);
        uploadInput.value = '';
    });

    document.getElementById('manualToggleBtn').addEventListener('click', function () {
        if (manualCard.classList.contains('d-none')) {
            openManual('人工录入车牌', '', config.mode === 'exit');
        } else {
            closeManual();
        }
    });

    document.getElementById('manualCancelBtn').addEventListener('click', closeManual);

    manualForm.addEventListener('submit', function (event) {
        event.preventDefault();
        clearFieldErrors(manualForm);
        const formData = new FormData(manualForm);
        const button = document.getElementById('manualSubmitBtn');
        setLoading(button, true, '提交中...');
        api(apiUrl, { formData: formData }).then(function (result) {
            setLoading(button, false);
            handleResult(result);
        });
    });

    window.addEventListener('beforeunload', stopCamera);
})();
