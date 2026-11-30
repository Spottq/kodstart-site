const notificationMenu = document.querySelector('.notification-menu');

if (notificationMenu) {
    const trigger = notificationMenu.querySelector('summary');
    const content = notificationMenu.querySelector('.notification-content');
    const badge = notificationMenu.querySelector('.notification-count');
    const feedback = notificationMenu.querySelector('.notification-feedback');
    const headers = { 'X-Requested-With': 'XMLHttpRequest' };
    let loadController;

    function showFeedback(message) {
        feedback.textContent = message;
        feedback.hidden = !message;
    }

    function updateBadge(count) {
        badge.textContent = count;
        badge.hidden = count === 0;
        trigger.setAttribute('aria-label', count ? 'Уведомления, непрочитанных ' + count : 'Уведомления');
    }

    async function loadNotifications(page = 1, moveFocus = false) {
        loadController?.abort();
        const controller = new AbortController();
        loadController = controller;
        const url = new URL(notificationMenu.dataset.notificationsUrl, window.location.origin);
        url.searchParams.set('page', page);
        showFeedback('Загрузка уведомлений…');
        try {
            const response = await fetch(url, { headers, signal: controller.signal });
            if (!response.ok || response.redirected) {
                throw new Error('Notifications request failed');
            }
            const html = await response.text();
            if (controller.signal.aborted) return;
            content.innerHTML = html;
            const count = Number(content.firstElementChild?.dataset.unreadCount);
            if (!Number.isNaN(count)) updateBadge(count);
            content.scrollTop = 0;
            showFeedback('');
            if (moveFocus) content.focus();
        } catch {
            if (!controller.signal.aborted) {
                showFeedback('Не удалось загрузить уведомления.');
            }
        }
    }

    function closeNotifications() {
        notificationMenu.open = false;
        trigger.focus();
    }

    notificationMenu.addEventListener('toggle', () => {
        if (notificationMenu.open) {
            loadNotifications();
        } else {
            loadController?.abort();
        }
    });
    notificationMenu.querySelector('.notification-close').addEventListener('click', closeNotifications);

    document.addEventListener('click', (event) => {
        if (notificationMenu.open && !notificationMenu.contains(event.target)) {
            notificationMenu.open = false;
        }
    });
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && notificationMenu.open) {
            event.preventDefault();
            closeNotifications();
        }
    });

    content.addEventListener('click', (event) => {
        const button = event.target.closest('[data-notification-page]');
        if (button) loadNotifications(button.dataset.notificationPage, true);
    });

    content.addEventListener('submit', async (event) => {
        const form = event.target;
        if (!form.matches('.notification-mark')) return;
        event.preventDefault();

        const buttons = content.querySelectorAll('.notification-mark button');
        if (form.querySelector('button')?.disabled) return;
        buttons.forEach((button) => { button.disabled = true; });
        try {
            const response = await fetch(form.action, { method: 'POST', headers, body: new FormData(form) });
            if (!response.ok || response.redirected) {
                throw new Error('Marking the notification failed');
            }
            const { unread_count } = await response.json();
            const item = form.closest('.notification-item');
            item.classList.remove('notification-unread');
            item.querySelector('.notification-new')?.remove();
            if (form.contains(document.activeElement)) {
                (item.querySelector('a') || content).focus();
            }
            form.remove();
            updateBadge(unread_count);
            showFeedback('Уведомление прочитано.');
        } catch {
            showFeedback('Не удалось отметить уведомление прочитанным.');
        } finally {
            buttons.forEach((button) => { button.disabled = false; });
        }
    });

    if (notificationMenu.open) loadNotifications();
}
