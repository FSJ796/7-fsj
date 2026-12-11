/* 全局工具：Ajax 封装、Toast 提示、表单错误展示 */
const $ = function (selector, root) {
    return (root || document).querySelector(selector);
};
const $$ = function (selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
};

function getCookie(name) {
    const match = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'));
    return match ? decodeURIComponent(match[2]) : '';
}

function escapeHtml(text) {
    return String(text === undefined || text === null ? '' : text)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

async function api(url, options) {
    options = options || {};
    const method = options.method || 'POST';
    const init = {
        method: method,
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        credentials: 'same-origin'
    };
    if (method !== 'GET') {
        init.headers['X-CSRFToken'] = getCookie('csrftoken');
    }
    if (options.formData) {
        init.body = options.formData;
    } else if (options.data) {
        init.headers['Content-Type'] = 'application/json';
        init.body = JSON.stringify(options.data);
    }

    let response;
    try {
        response = await fetch(url, init);
    } catch (error) {
        toast('网络请求失败，请确认服务已启动', 'danger');
        throw error;
    }

    let payload;
    try {
        payload = await response.json();
    } catch (error) {
        toast('服务器返回了非预期内容（HTTP ' + response.status + '）', 'danger');
        throw error;
    }

    if (payload.data && payload.data.login_required) {
        toast('登录已失效，正在跳转登录页', 'warning');
        setTimeout(function () { location.href = '/login/'; }, 900);
    }
    return payload;
}

function toast(message, type) {
    type = type || 'success';
    const container = document.getElementById('toastContainer');
    if (!container) { return; }
    const wrapper = document.createElement('div');
    wrapper.className = 'toast align-items-center text-bg-' + type + ' border-0';
    wrapper.setAttribute('role', 'alert');
    wrapper.innerHTML = '<div class="d-flex">'
        + '<div class="toast-body">' + escapeHtml(message) + '</div>'
        + '<button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>'
        + '</div>';
    container.appendChild(wrapper);
    const instance = new bootstrap.Toast(wrapper, { delay: 3200 });
    instance.show();
    wrapper.addEventListener('hidden.bs.toast', function () { wrapper.remove(); });
}

function clearFieldErrors(form) {
    if (!form) { return; }
    $$('.is-invalid', form).forEach(function (el) { el.classList.remove('is-invalid'); });
    $$('.invalid-feedback', form).forEach(function (el) { el.remove(); });
}

function showFieldErrors(form, errors) {
    if (!form || !errors) { return; }
    Object.keys(errors).forEach(function (field) {
        let input = form.querySelector('[name="' + field + '"]');
        if (!input) {
            let feedback = document.createElement('div');
            feedback.className = 'invalid-feedback d-block';
            feedback.textContent = errors[field].join('；');
            form.appendChild(feedback);
            return;
        }
        if (input.type === 'file') {
            input = input.closest('.mb-3') || input.parentElement;
        }
        input.classList.add('is-invalid');
        const feedback = document.createElement('div');
        feedback.className = 'invalid-feedback';
        feedback.textContent = errors[field].join('；');
        (input.parentElement || form).appendChild(feedback);
    });
}

function setLoading(button, loading, text) {
    if (!button) { return; }
    if (loading) {
        button.dataset.originalText = button.innerHTML;
        button.disabled = true;
        button.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>' + (text || '处理中...');
    } else {
        button.disabled = false;
        if (button.dataset.originalText) { button.innerHTML = button.dataset.originalText; }
    }
}
