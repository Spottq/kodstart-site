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
        toggle.setAttribute('aria-pressed', String(theme === 'dark'));
        toggle.hidden = false;

        toggle.addEventListener('click', () => {
            theme = theme === 'dark' ? 'light' : 'dark';
            root.dataset.theme = theme;
            toggle.setAttribute('aria-pressed', String(theme === 'dark'));

            try {
                localStorage.setItem(storageKey, theme);
            } catch {}
        });
    });
})();
