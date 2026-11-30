(() => {
    const root = document.documentElement;
    const storageKey = 'kodstart-theme';
    let theme = 'light';

    try {
        if (localStorage.getItem(storageKey) === 'dark') {
            theme = 'dark';
        }
    } catch {}

    root.dataset.theme = theme;

    document.addEventListener('DOMContentLoaded', () => {
        const toggle = document.querySelector('.theme-toggle');
        if (!toggle) return;
        const updateLabel = () => {
            const isDark = theme === 'dark';
            const label = isDark ? 'Светлая тема' : 'Тёмная тема';
            toggle.setAttribute('aria-pressed', String(isDark));
            toggle.setAttribute('aria-label', label);
            toggle.title = label;
        };
        updateLabel();
        toggle.hidden = false;

        toggle.addEventListener('click', () => {
            theme = theme === 'dark' ? 'light' : 'dark';
            root.dataset.theme = theme;
            updateLabel();

            try {
                localStorage.setItem(storageKey, theme);
            } catch {}
        });
    });
})();
