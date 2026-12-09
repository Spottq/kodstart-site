(() => {
    const API = window.KMPO_API_BASE || 'https://82-38-96-93.sslip.io';
    const TOKEN_KEY = 'kmpo-auth-token';
    const THEME_KEY = 'kmpo-theme';

    const state = {
        token: localStorage.getItem(TOKEN_KEY) || '',
        user: null,
        meta: null,
        filters: {
            q: '',
            department: '',
            specialty: '',
            source: '',
            cities: [],
            work_format: '',
            practice: '',
            schedule: '',
            course: '',
            paid: false,
            sort: 'newest',
            page: 1,
        },
        catalog: null,
        collegeTab: 'college',
    };

    const headerEl = document.getElementById('app-header');
    const rootEl = document.getElementById('app-root');
    const toastEl = document.getElementById('spa-toast');
    let toastTimer = null;

    function esc(val) {
        return String(val ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function safeExternalUrl(url) {
        try {
            const parsed = new URL(url);
            return (parsed.protocol === 'http:' || parsed.protocol === 'https:') ? parsed.href : '';
        } catch {
            return '';
        }
    }

    function showToast(msg, isError = false) {
        clearTimeout(toastTimer);
        toastEl.textContent = msg;
        toastEl.classList.toggle('is-error', isError);
        toastEl.classList.remove('hidden');
        toastTimer = setTimeout(() => toastEl.classList.add('hidden'), 3600);
    }

    async function apiFetch(path, options = {}) {
        const headers = { ...(options.headers || {}) };
        if (options.body && !(options.body instanceof FormData)) {
            headers['Content-Type'] = 'application/json';
        }
        if (state.token) {
            headers['Authorization'] = `Bearer ${state.token}`;
        }
        const resp = await fetch(`${API}${path}`, { ...options, headers });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
            const err = new Error(data.error || `Ошибка сервера (${resp.status})`);
            err.status = resp.status;
            err.data = data;
            throw err;
        }
        return data;
    }

    function setToken(token) {
        state.token = token || '';
        if (state.token) {
            localStorage.setItem(TOKEN_KEY, state.token);
        } else {
            localStorage.removeItem(TOKEN_KEY);
        }
    }

    function toggleTheme() {
        const isDark = document.documentElement.dataset.theme === 'dark';
        const next = isDark ? 'light' : 'dark';
        document.documentElement.dataset.theme = next;
        localStorage.setItem(THEME_KEY, next);
        renderHeader();
    }

    function icon(name) {
        return `<span class="material-symbols-outlined" aria-hidden="true">${name}</span>`;
    }

    function renderHeader() {
        const isDark = document.documentElement.dataset.theme === 'dark';
        const user = state.user;
        const route = parseRoute();

        headerEl.innerHTML = `
            <a class="brand" href="#/">
                <span class="brand-mark material-symbols-outlined" aria-hidden="true">school</span>
                КМПО Стажировки
            </a>
            <div class="navbar-tools">
                ${route.name === 'home' ? `
                    <form class="catalog-search" id="top-search-form" role="search">
                        <span class="search-icon material-symbols-outlined" aria-hidden="true">search</span>
                        <input type="search" id="catalog-query" placeholder="Название, компания, навык или код (09.02.07, Python, 1С…)" value="${esc(state.filters.q)}">
                        <button class="button button-primary search-submit" type="submit">Найти</button>
                    </form>
                ` : '<div class="catalog-search-spacer"><a class="catalog-link" href="#/">← В каталог</a></div>'}
                <nav class="account-nav" aria-label="Аккаунт">
                    <button class="icon-link theme-toggle" type="button" id="theme-toggle-btn" title="${isDark ? 'Светлая тема' : 'Тёмная тема'}">
                        ${icon(isDark ? 'light_mode' : 'dark_mode')}
                    </button>
                    ${user && user.role === 'applicant' ? `
                        <a class="icon-link" href="#/saved" title="Избранное" aria-label="Избранное">${icon('bookmark')}</a>
                    ` : ''}
                    ${user && (user.role === 'college' || user.is_superuser) ? `
                        <a class="icon-link" href="#/college" title="Кабинет колледжа" aria-label="Кабинет колледжа">${icon('school')}</a>
                    ` : ''}
                    <a class="icon-link profile-link" href="${user ? '#/profile' : '#/login'}" title="${user ? 'Мой профиль' : 'Войти'}">
                        ${icon('person')}
                    </a>
                </nav>
            </div>
        `;

        document.getElementById('theme-toggle-btn')?.addEventListener('click', toggleTheme);
        document.getElementById('top-search-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            state.filters.q = document.getElementById('catalog-query').value.trim();
            state.filters.page = 1;
            loadAndRenderCatalog();
        });
    }

    function parseRoute() {
        const hash = (window.location.hash || '#/').replace(/^#/, '');
        const [rawPath] = hash.split('?');
        const path = rawPath || '/';
        let m;
        if ((m = path.match(/^\/internship\/(\d+)\/?$/))) return { name: 'detail', id: Number(m[1]) };
        if (path === '/login') return { name: 'login' };
        if (path === '/register') return { name: 'register' };
        if (path === '/profile') return { name: 'profile' };
        if (path === '/saved') return { name: 'saved' };
        if (path === '/applications') return { name: 'applications' };
        if (path === '/college') return { name: 'college' };
        if (path === '/college/new') return { name: 'college_new' };
        if ((m = path.match(/^\/college\/edit\/(\d+)\/?$/))) return { name: 'college_edit', id: Number(m[1]) };
        return { name: 'home' };
    }

    function buildCatalogQuery() {
        const p = new URLSearchParams();
        const f = state.filters;
        if (f.q) p.set('q', f.q);
        if (f.department) p.set('department', f.department);
        if (f.specialty) p.set('specialty', f.specialty);
        if (f.source) p.set('source', f.source);
        f.cities.forEach((c) => p.append('city', c));
        if (f.work_format) p.set('work_format', f.work_format);
        if (f.practice) p.set('practice', f.practice);
        if (f.schedule) p.set('schedule', f.schedule);
        if (f.course) p.set('course', f.course);
        if (f.paid) p.set('paid', '1');
        if (f.sort && f.sort !== 'newest') p.set('sort', f.sort);
        if (f.page > 1) p.set('page', String(f.page));
        return p.toString();
    }

    async function handleExternalClick(internshipId, fallbackUrl) {
        const safeUrl = safeExternalUrl(fallbackUrl);
        if (safeUrl) {
            window.open(safeUrl, '_blank', 'noopener,noreferrer');
        }
        try {
            await apiFetch(`/api/internships/${internshipId}/click/`, { method: 'POST', keepalive: true });
        } catch {
            // Переход на внешний сайт уже открыт
        }
    }

    function renderCard(item, savedSet) {
        const isCollege = item.origin === 'college';
        const isMine = state.user?.preferred_specialty && state.user.preferred_specialty === item.specialty;
        const isSaved = savedSet.has(item.id);
        const safeUrl = safeExternalUrl(item.source_url);

        return `
            <article class="internship-card">
                <div class="card-heading">
                    <span class="company-mark material-symbols-outlined" aria-hidden="true">${isCollege ? 'school' : 'business_center'}</span>
                    <div class="card-title">
                        <div class="card-title-row">
                            <h3><a href="#/internship/${item.id}">${esc(item.title)}</a></h3>
                            ${isMine ? '<span class="match-badge">Ваша специальность</span>' : ''}
                        </div>
                        <p class="card-company">
                            ${esc(item.company_name)}
                            <span class="source-pill ${isCollege ? 'is-college' : ''}">
                                ${icon(isCollege ? 'verified' : 'public')}
                                ${esc(item.source_name)}
                            </span>
                        </p>
                    </div>
                    <div class="card-heading-right">
                        <p class="card-salary">
                            <span class="salary-label">Оплата</span>
                            <strong>${esc(item.salary_display)}</strong>
                        </p>
                        ${state.user?.role === 'applicant' ? `
                            <button class="icon-link bookmark-btn ${isSaved ? 'is-saved' : ''}" type="button" data-save-id="${item.id}" title="${isSaved ? 'Убрать из избранного' : 'В избранное'}">
                                ${icon('bookmark')}
                            </button>
                        ` : ''}
                    </div>
                </div>

                <dl class="card-facts">
                    <div class="fact fact-direction"><dd>${esc(item.specialty_display)}</dd></div>
                    ${item.minimum_course ? `<div class="fact"><dd>${icon('school')}От ${item.minimum_course}-го курса</dd></div>` : ''}
                    ${item.city ? `<div class="fact"><dd>${icon('location_on')}${esc(item.city)}</dd></div>` : ''}
                    ${item.work_format_display ? `<div class="fact"><dd>${icon('laptop_chromebook')}${esc(item.work_format_display)}</dd></div>` : ''}
                    ${item.schedule_display ? `<div class="fact"><dd>${icon('schedule')}${esc(item.schedule_display)}</dd></div>` : ''}
                    ${item.duration_display ? `<div class="fact"><dd>${icon('calendar_month')}${esc(item.duration_display)}</dd></div>` : ''}
                </dl>

                ${item.skills?.length ? `
                    <ul class="skill-tags">${item.skills.slice(0, 5).map((s) => `<li class="skill-tag">${esc(s)}</li>`).join('')}</ul>
                ` : ''}

                ${(item.requirements || item.conditions) ? `
                    <div class="card-details">
                        ${item.requirements ? `<div><h4>Требования</h4><p class="clamp-text">${esc(item.requirements)}</p></div>` : ''}
                        ${item.conditions ? `<div><h4>Условия и описание</h4><p class="clamp-text">${esc(item.conditions)}</p></div>` : ''}
                    </div>
                ` : ''}

                <div class="card-footer">
                    ${item.practice_available && item.practice_status === 'approved' ? `
                        <p class="practice-label">${icon('check_circle')}Подходит для практики · подтверждено${item.reviewed_by_college ? ` (${esc(item.reviewed_by_college)})` : ''}</p>
                    ` : ''}
                    <div class="card-footer-actions">
                        <a class="button button-outline" href="#/internship/${item.id}">Подробнее</a>
                        ${safeUrl ? `
                            <button class="button button-primary external-apply-btn" type="button" data-go-id="${item.id}" data-go-url="${esc(safeUrl)}">
                                Откликнуться на ${esc(item.source_name)} ${icon('open_in_new')}
                            </button>
                        ` : ''}
                    </div>
                </div>
            </article>
        `;
    }

    async function loadAndRenderCatalog() {
        renderHeader();
        rootEl.innerHTML = '<div class="spa-loading">Загрузка стажировок…</div>';
        try {
            const qs = buildCatalogQuery();
            const data = await apiFetch(`/api/internships/${qs ? `?${qs}` : ''}`);
            state.catalog = data;
            renderCatalogView();
        } catch (err) {
            rootEl.innerHTML = `<div class="workspace-width"><div class="empty-state"><h3>Не удалось загрузить каталог</h3><p>${esc(err.message)}</p></div></div>`;
        }
    }

    function renderCatalogView() {
        const m = state.meta;
        const f = state.filters;
        const data = state.catalog;
        const savedSet = new Set(data.saved_ids || []);
        const hasExtra = Boolean(f.practice || f.schedule || f.course || f.paid);
        const cityLabel = f.cities.length > 1 ? `Выбрано ${f.cities.length}` : (f.cities[0] || 'Все города');

        rootEl.innerHTML = `
            <main class="page-grid main-container">
                <aside class="filters" aria-labelledby="filters-title">
                    <h2 class="filters-title" id="filters-title">${icon('tune')} Фильтры</h2>
                    <form class="filters-form" id="catalog-filters">
                        <div class="filter-field">
                            <label for="f-department">Отделение КМПО</label>
                            <div class="select-field">
                                <select id="f-department">
                                    <option value="">Все отделения</option>
                                    ${m.departments.map((d) => `<option value="${esc(d.value)}" ${f.department === d.value ? 'selected' : ''}>${esc(d.label)}</option>`).join('')}
                                </select>
                                ${icon('expand_more')}
                            </div>
                        </div>

                        <div class="filter-field">
                            <label for="f-specialty">Специальность (ФГОС)</label>
                            <div class="select-field">
                                <select id="f-specialty">
                                    <option value="">Все специальности КМПО</option>
                                    ${m.specialty_groups.map((g) => `
                                        <optgroup label="${esc(g.label)}">
                                            ${g.items.map((sp) => `<option value="${esc(sp.value)}" ${f.specialty === sp.value ? 'selected' : ''}>${esc(sp.label)}</option>`).join('')}
                                        </optgroup>
                                    `).join('')}
                                </select>
                                ${icon('expand_more')}
                            </div>
                        </div>

                        <div class="filter-field">
                            <label for="f-source">Источник</label>
                            <div class="select-field">
                                <select id="f-source">
                                    <option value="">Все сайты и колледж</option>
                                    ${m.sources.map((s) => `<option value="${esc(s.value)}" ${f.source === s.value ? 'selected' : ''}>${esc(s.label)}</option>`).join('')}
                                </select>
                                ${icon('expand_more')}
                            </div>
                        </div>

                        <div class="filter-field">
                            <span class="filter-label">Города</span>
                            <button type="button" class="city-trigger" id="open-city-dialog">
                                <span>${esc(cityLabel)}</span>
                                ${icon('expand_more')}
                            </button>
                        </div>

                        <div class="filter-field">
                            <label for="f-format">Формат работы</label>
                            <div class="select-field">
                                <select id="f-format">
                                    <option value="">Любой формат</option>
                                    ${m.work_formats.map((wf) => `<option value="${esc(wf.value)}" ${f.work_format === wf.value ? 'selected' : ''}>${esc(wf.label)}</option>`).join('')}
                                </select>
                                ${icon('expand_more')}
                            </div>
                        </div>

                        <details class="extra-filters" ${hasExtra ? 'open' : ''}>
                            <summary>Дополнительные фильтры ${icon('expand_more')}</summary>
                            <div class="extra-filter-fields">
                                <div class="filter-field">
                                    <label for="f-practice">Практика КМПО</label>
                                    <div class="select-field">
                                        <select id="f-practice">
                                            <option value="">Любые стажировки</option>
                                            <option value="verified" ${f.practice === 'verified' ? 'selected' : ''}>Подтверждено колледжем</option>
                                            <option value="any" ${f.practice === 'any' ? 'selected' : ''}>Подходит для практики</option>
                                        </select>
                                        ${icon('expand_more')}
                                    </div>
                                </div>
                                <div class="filter-field">
                                    <label for="f-schedule">График работы</label>
                                    <div class="select-field">
                                        <select id="f-schedule">
                                            <option value="">Любой график</option>
                                            ${m.schedules.map((sc) => `<option value="${esc(sc.value)}" ${f.schedule === sc.value ? 'selected' : ''}>${esc(sc.label)}</option>`).join('')}
                                        </select>
                                        ${icon('expand_more')}
                                    </div>
                                </div>
                                <div class="filter-field">
                                    <label for="f-course">Ваш курс</label>
                                    <div class="select-field">
                                        <select id="f-course">
                                            <option value="">Любой курс</option>
                                            ${m.courses.map((c) => `<option value="${esc(c.value)}" ${f.course === String(c.value) ? 'selected' : ''}>${esc(c.label)}</option>`).join('')}
                                        </select>
                                        ${icon('expand_more')}
                                    </div>
                                </div>
                                <label class="filter-checkbox">
                                    <input type="checkbox" id="f-paid" ${f.paid ? 'checked' : ''}>
                                    Только оплачиваемые
                                </label>
                            </div>
                        </details>

                        <div class="filter-actions">
                            <button class="button button-primary" type="submit">Применить фильтры</button>
                            <button class="filter-reset" type="button" id="reset-filters-btn">Сбросить фильтры</button>
                        </div>
                    </form>
                </aside>

                <section class="internships">
                    <nav class="department-chips" aria-label="Отделения КМПО">
                        <button type="button" class="dept-chip ${!f.department && !f.specialty ? 'is-active' : ''}" data-dept="">Все отделения</button>
                        ${m.departments.map((d) => `
                            <button type="button" class="dept-chip ${f.department === d.value ? 'is-active' : ''}" data-dept="${esc(d.value)}">${esc(d.label)}</button>
                        `).join('')}
                        ${state.user?.preferred_specialty ? `
                            <button type="button" class="dept-chip dept-chip-mine ${f.specialty === state.user.preferred_specialty ? 'is-active' : ''}" id="my-specialty-chip">
                                Моя специальность (${esc(state.user.preferred_specialty)})
                            </button>
                        ` : ''}
                    </nav>

                    <div class="results-heading">
                        <div>
                            <h1>Стажировки для студентов КМПО</h1>
                            <span>Найдено ${data.total_found} · Только для студентов колледжа (СПО), вакансии с требованием вуза отсеиваются</span>
                        </div>
                        <div class="sort-bar">
                            <button type="button" class="sort-link ${f.sort === 'newest' ? 'is-active' : ''}" data-sort="newest">Сначала новые</button>
                            <button type="button" class="sort-link ${f.sort === 'salary' ? 'is-active' : ''}" data-sort="salary">По зарплате</button>
                            <button type="button" class="sort-link ${f.sort === 'college' ? 'is-active' : ''}" data-sort="college">От колледжа</button>
                        </div>
                    </div>

                    <div class="results-list">
                        ${data.items.length
                            ? data.items.map((item) => renderCard(item, savedSet)).join('')
                            : '<div class="empty-state">' + icon('search_off') + '<h3>Стажировки не найдены</h3><p>Попробуйте изменить запрос или фильтры.</p></div>'
                        }
                    </div>

                    ${data.num_pages > 1 ? `
                        <nav class="pagination">
                            ${data.has_previous ? `<button type="button" class="button button-outline" data-page="${data.page - 1}">Назад</button>` : ''}
                            <span>Страница ${data.page} из ${data.num_pages}</span>
                            ${data.has_next ? `<button type="button" class="button button-outline" data-page="${data.page + 1}">Вперёд</button>` : ''}
                        </nav>
                    ` : ''}
                </section>
            </main>

            <dialog class="city-dialog" id="city-dialog">
                <div class="city-dialog-header">
                    <div class="city-dialog-heading">
                        <h2>Выберите города</h2>
                        <button type="button" class="icon-link" id="close-city-dialog">${icon('close')}</button>
                    </div>
                </div>
                <div class="city-options">
                    ${m.cities.map((c) => `
                        <label class="city-option">
                            <input type="checkbox" name="city-opt" value="${esc(c)}" ${f.cities.includes(c) ? 'checked' : ''}>
                            <span>${esc(c)}</span>
                        </label>
                    `).join('')}
                </div>
                <div class="city-dialog-actions">
                    <button type="button" class="button" id="clear-city-dialog">Очистить</button>
                    <button type="button" class="button button-primary" id="apply-city-dialog">Применить</button>
                </div>
            </dialog>
        `;

        document.getElementById('catalog-filters').addEventListener('submit', (e) => {
            e.preventDefault();
            f.department = document.getElementById('f-department').value;
            f.specialty = document.getElementById('f-specialty').value;
            f.source = document.getElementById('f-source').value;
            f.work_format = document.getElementById('f-format').value;
            f.practice = document.getElementById('f-practice').value;
            f.schedule = document.getElementById('f-schedule').value;
            f.course = document.getElementById('f-course').value;
            f.paid = document.getElementById('f-paid').checked;
            f.page = 1;
            loadAndRenderCatalog();
        });

        document.getElementById('reset-filters-btn').addEventListener('click', () => {
            Object.assign(f, {
                department: '', specialty: '', source: '', cities: [],
                work_format: '', practice: '', schedule: '', course: '',
                paid: false, page: 1,
            });
            loadAndRenderCatalog();
        });

        rootEl.querySelectorAll('[data-dept]').forEach((btn) => {
            btn.addEventListener('click', () => {
                f.department = btn.dataset.dept;
                f.specialty = '';
                f.page = 1;
                loadAndRenderCatalog();
            });
        });

        document.getElementById('my-specialty-chip')?.addEventListener('click', () => {
            f.specialty = state.user.preferred_specialty;
            f.department = '';
            f.page = 1;
            loadAndRenderCatalog();
        });

        rootEl.querySelectorAll('[data-sort]').forEach((btn) => {
            btn.addEventListener('click', () => {
                f.sort = btn.dataset.sort;
                f.page = 1;
                loadAndRenderCatalog();
            });
        });

        rootEl.querySelectorAll('[data-page]').forEach((btn) => {
            btn.addEventListener('click', () => {
                f.page = Number(btn.dataset.page);
                loadAndRenderCatalog();
                window.scrollTo({ top: 0, behavior: 'smooth' });
            });
        });

        const dlg = document.getElementById('city-dialog');
        document.getElementById('open-city-dialog')?.addEventListener('click', () => dlg.showModal());
        document.getElementById('close-city-dialog')?.addEventListener('click', () => dlg.close());
        document.getElementById('clear-city-dialog')?.addEventListener('click', () => {
            dlg.querySelectorAll('input[name="city-opt"]').forEach((cb) => { cb.checked = false; });
        });
        document.getElementById('apply-city-dialog')?.addEventListener('click', () => {
            f.cities = Array.from(dlg.querySelectorAll('input[name="city-opt"]:checked')).map((cb) => cb.value);
            f.page = 1;
            dlg.close();
            loadAndRenderCatalog();
        });

        bindCardActions();
    }

    function bindCardActions() {
        rootEl.querySelectorAll('[data-go-id]').forEach((btn) => {
            btn.addEventListener('click', () => {
                handleExternalClick(Number(btn.dataset.goId), btn.dataset.goUrl);
            });
        });
        rootEl.querySelectorAll('[data-save-id]').forEach((btn) => {
            btn.addEventListener('click', async () => {
                const id = Number(btn.dataset.saveId);
                try {
                    const res = await apiFetch(`/api/saved/${id}/toggle/`, { method: 'POST' });
                    btn.classList.toggle('is-saved', res.is_saved);
                    showToast(res.is_saved ? 'Добавлено в избранное' : 'Убрано из избранного');
                } catch (err) {
                    showToast(err.message, true);
                }
            });
        });
    }

    async function renderDetail(id) {
        renderHeader();
        rootEl.innerHTML = '<div class="spa-loading">Загрузка стажировки…</div>';
        try {
            const data = await apiFetch(`/api/internships/${id}/`);
            const item = data.item;
            const safeUrl = safeExternalUrl(item.source_url);
            const isCollege = item.origin === 'college';

            rootEl.innerHTML = `
                <main class="workspace-width workspace-main">
                    <div class="detail-breadcrumbs">
                        <a class="button button-outline" href="#/">← Назад к каталогу</a>
                        <div class="detail-share-group">
                            ${state.user?.role === 'applicant' ? `
                                <button class="button button-outline" type="button" id="detail-save-btn">
                                    ${icon('bookmark')} ${data.is_saved ? 'В избранном' : 'Сохранить'}
                                </button>
                            ` : ''}
                            ${data.can_manage ? `
                                <a class="button button-outline" href="#/college/edit/${item.id}">${icon('edit')} Редактировать</a>
                            ` : ''}
                            <button class="button button-outline" type="button" id="detail-share-btn">${icon('share')} Поделиться</button>
                        </div>
                    </div>

                    <div class="detail-layout">
                        <div class="detail-main">
                            <article class="surface-panel workspace-card">
                                <div class="workspace-card-heading">
                                    <div>
                                        <h1>${esc(item.title)}</h1>
                                        <p class="detail-company">
                                            ${esc(item.company_name)}
                                            <span class="source-pill ${isCollege ? 'is-college' : ''}">
                                                ${icon(isCollege ? 'verified' : 'public')}
                                                ${esc(item.source_name)}
                                            </span>
                                            ${item.city ? ` · ${esc(item.city)}` : ''}
                                        </p>
                                    </div>
                                    <p class="detail-salary">
                                        <span>Оплата</span>
                                        <strong>${esc(item.salary_display)}</strong>
                                    </p>
                                </div>

                                <dl class="card-facts">
                                    <div class="fact fact-direction"><dd>${esc(item.specialty_display)}</dd></div>
                                    <div class="fact"><dd>${esc(item.department_display)}</dd></div>
                                    ${item.minimum_course ? `<div class="fact"><dd>${icon('school')}От ${item.minimum_course}-го курса</dd></div>` : ''}
                                    ${item.work_format_display ? `<div class="fact"><dd>${icon('laptop_chromebook')}${esc(item.work_format_display)}</dd></div>` : ''}
                                    ${item.schedule_display ? `<div class="fact"><dd>${icon('schedule')}${esc(item.schedule_display)}</dd></div>` : ''}
                                    ${item.duration_display ? `<div class="fact"><dd>${icon('calendar_month')}${esc(item.duration_display)}</dd></div>` : ''}
                                    <div class="fact"><dd>${icon('visibility')}${item.views_count}</dd></div>
                                </dl>

                                ${item.skills?.length ? `
                                    <div><h2>Ключевые навыки</h2><ul class="skill-tags">${item.skills.map((s) => `<li class="skill-tag">${esc(s)}</li>`).join('')}</ul></div>
                                ` : ''}

                                ${item.practice_available && item.practice_status !== 'rejected' ? `
                                    <div class="practice-box">
                                        <div class="practice-box-title">${icon('school')}<strong>${item.practice_status === 'approved' ? 'Подтверждено колледжем для производственной практики' : 'Заявлено для практики'}</strong></div>
                                        ${item.reviewed_by_college ? `<p>Проверено: <strong>${esc(item.reviewed_by_college)}</strong></p>` : ''}
                                        ${item.practice_documents ? '<p>Оформляется договор и отчётные документы для колледжа.</p>' : ''}
                                        ${item.practice_comment ? `<p>Комментарий: ${esc(item.practice_comment)}</p>` : ''}
                                    </div>
                                ` : ''}

                                ${item.requirements ? `<div class="detail-section"><h2>Требования к студенту</h2><p class="pre-text">${esc(item.requirements)}</p></div>` : ''}
                                ${item.conditions ? `<div class="detail-section"><h2>Условия стажировки и описание</h2><p class="pre-text">${esc(item.conditions)}</p></div>` : ''}

                                <div class="detail-apply-box">
                                    ${safeUrl ? `
                                        <h2>Отклик на сайте-источнике</h2>
                                        <p class="muted-note">Кнопка откроет оригинальную страницу стажировки на сайте <strong>${esc(item.source_name)}</strong>, где можно подать отклик напрямую.</p>
                                        <div class="workspace-card-actions">
                                            <button class="button button-primary external-apply-btn" type="button" id="detail-go-btn">
                                                Откликнуться на ${esc(item.source_name)} ${icon('open_in_new')}
                                            </button>
                                            ${data.existing_application ? '<a class="button button-outline" href="#/applications">Мои отклики</a>' : ''}
                                        </div>
                                    ` : `
                                        <h2>Отклик через колледж КМПО</h2>
                                        <p class="muted-note">Эта стажировка добавлена представителем колледжа без внешней ссылки. Уточните порядок направления у куратора практики.</p>
                                    `}
                                </div>
                            </article>
                        </div>

                        <aside class="detail-sidebar">
                            <section class="surface-panel workspace-card">
                                <h2>О стажировке и источнике</h2>
                                <dl class="account-details">
                                    <div><dt>Отделение КМПО</dt><dd>${esc(item.department_display)}</dd></div>
                                    <div><dt>Специальность</dt><dd>${esc(item.specialty_display)}</dd></div>
                                    <div><dt>Источник</dt><dd>${esc(item.source_name)}</dd></div>
                                    <div><dt>Происхождение</dt><dd>${esc(item.origin_display)}</dd></div>
                                    ${item.city ? `<div><dt>Город</dt><dd>${esc(item.city)}</dd></div>` : ''}
                                    <div><dt>Переходов к отклику</dt><dd>${item.clicks_count}</dd></div>
                                </dl>
                            </section>

                            ${data.similar?.length ? `
                                <section class="surface-panel workspace-card">
                                    <h2>Похожие по специальности</h2>
                                    <ul class="sidebar-links">
                                        ${data.similar.map((s) => `
                                            <li><a href="#/internship/${s.id}"><strong>${esc(s.title)}</strong><span>${esc(s.company_name)} · ${esc(s.salary_display)}</span></a></li>
                                        `).join('')}
                                    </ul>
                                </section>
                            ` : ''}
                        </aside>
                    </div>
                </main>
            `;

            document.getElementById('detail-go-btn')?.addEventListener('click', () => handleExternalClick(item.id, safeUrl));
            document.getElementById('detail-share-btn')?.addEventListener('click', async () => {
                try {
                    await navigator.clipboard.writeText(window.location.href);
                    showToast('Ссылка скопирована');
                } catch {}
            });
            document.getElementById('detail-save-btn')?.addEventListener('click', async (e) => {
                try {
                    const res = await apiFetch(`/api/saved/${item.id}/toggle/`, { method: 'POST' });
                    e.currentTarget.innerHTML = `${icon('bookmark')} ${res.is_saved ? 'В избранном' : 'Сохранить'}`;
                    showToast(res.is_saved ? 'Добавлено в избранное' : 'Убрано из избранного');
                } catch (err) {
                    showToast(err.message, true);
                }
            });
        } catch (err) {
            rootEl.innerHTML = `<main class="workspace-width workspace-main"><div class="empty-state"><h3>Ошибка</h3><p>${esc(err.message)}</p></div></main>`;
        }
    }

    function renderLogin() {
        renderHeader();
        rootEl.innerHTML = `
            <main class="workspace-width workspace-main">
                <section class="auth-panel surface-panel login-panel">
                    <h1>Вход в КМПО Стажировки</h1>
                    <form class="account-form" id="login-form">
                        <div class="form-field">
                            <label for="login-email">Электронная почта</label>
                            <input type="email" id="login-email" required placeholder="student@kmpo.ru">
                        </div>
                        <div class="form-field">
                            <label for="login-password">Пароль</label>
                            <input type="password" id="login-password" required>
                        </div>
                        <button class="button button-primary account-submit" type="submit">Войти</button>
                    </form>
                    <div class="auth-links">
                        <p>Ещё нет аккаунта? <a href="#/register">Зарегистрироваться</a></p>
                    </div>
                </section>
            </main>
        `;
        document.getElementById('login-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            try {
                const res = await apiFetch('/api/auth/login/', {
                    method: 'POST',
                    body: JSON.stringify({
                        email: document.getElementById('login-email').value.trim(),
                        password: document.getElementById('login-password').value,
                    }),
                });
                setToken(res.token);
                state.user = res.user;
                showToast('Вы вошли в аккаунт');
                window.location.hash = (res.user.role === 'college' || res.user.is_superuser) ? '#/college' : '#/profile';
            } catch (err) {
                showToast(err.message, true);
            }
        });
    }

    function renderRegister() {
        renderHeader();
        rootEl.innerHTML = `
            <main class="workspace-width workspace-main">
                <section class="surface-panel auth-panel registration-panel">
                    <h1>Создать аккаунт</h1>
                    <form class="account-form" id="reg-form">
                        <div class="form-field">
                            <label for="reg-role">Ваша роль</label>
                            <select id="reg-role">
                                <option value="applicant">Студент</option>
                                <option value="college">Представитель колледжа</option>
                            </select>
                        </div>
                        <div class="form-field"><label for="reg-name">ФИО</label><input id="reg-name" required></div>
                        <div class="form-field"><label for="reg-email">Электронная почта</label><input type="email" id="reg-email" required></div>
                        <div class="form-field"><label for="reg-pass">Пароль</label><input type="password" id="reg-pass" required minlength="4"></div>
                        <fieldset class="college-fields hidden" id="reg-college-fields">
                            <legend>Информация о колледже</legend>
                            <div class="form-field"><label for="reg-col-name">Название колледжа</label><input id="reg-col-name"></div>
                            <div class="form-field"><label for="reg-col-pos">Должность</label><input id="reg-col-pos"></div>
                            <div class="form-field"><label for="reg-col-phone">Рабочий телефон</label><input id="reg-col-phone"></div>
                            <div class="form-field"><label for="reg-col-email">Контактная почта колледжа</label><input type="email" id="reg-col-email"></div>
                        </fieldset>
                        <button class="button button-primary account-submit" type="submit">Зарегистрироваться</button>
                    </form>
                    <p class="auth-links">Уже есть аккаунт? <a href="#/login">Войти</a></p>
                </section>
            </main>
        `;
        const roleSel = document.getElementById('reg-role');
        const colFs = document.getElementById('reg-college-fields');
        roleSel.addEventListener('change', () => colFs.classList.toggle('hidden', roleSel.value !== 'college'));
        document.getElementById('reg-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            try {
                const payload = {
                    role: roleSel.value,
                    full_name: document.getElementById('reg-name').value.trim(),
                    email: document.getElementById('reg-email').value.trim(),
                    password: document.getElementById('reg-pass').value,
                    college_name: document.getElementById('reg-col-name').value.trim(),
                    position: document.getElementById('reg-col-pos').value.trim(),
                    contact_phone: document.getElementById('reg-col-phone').value.trim(),
                    contact_email: document.getElementById('reg-col-email').value.trim(),
                };
                const res = await apiFetch('/api/auth/register/', { method: 'POST', body: JSON.stringify(payload) });
                setToken(res.token);
                state.user = res.user;
                showToast('Аккаунт создан');
                window.location.hash = '#/profile';
            } catch (err) {
                showToast(err.message, true);
            }
        });
    }

    function studentTabsHtml(active) {
        return `
            <nav class="workspace-tabs">
                <a href="#/profile" ${active === 'profile' ? 'aria-current="page"' : ''}>Профиль</a>
                <a href="#/applications" ${active === 'applications' ? 'aria-current="page"' : ''}>Мои отклики</a>
                <a href="#/saved" ${active === 'saved' ? 'aria-current="page"' : ''}>Избранное</a>
            </nav>
        `;
    }

    function renderProfile() {
        renderHeader();
        if (!state.user) { window.location.hash = '#/login'; return; }
        const u = state.user;
        const m = state.meta;

        rootEl.innerHTML = `
            <main class="workspace-width workspace-main">
                ${u.role === 'applicant' ? studentTabsHtml('profile') : ''}
                <div class="profile-layout">
                    <section class="surface-panel workspace-card">
                        <div class="profile-identity">
                            <span class="intro-mark material-symbols-outlined" aria-hidden="true">person</span>
                            <div>
                                <h1>${esc(u.full_name || u.email)}</h1>
                                <p>${esc(u.role_display)}</p>
                            </div>
                        </div>
                        <dl class="account-details">
                            <div><dt>ФИО</dt><dd>${esc(u.full_name || 'Не указано')}</dd></div>
                            <div><dt>Электронная почта</dt><dd>${esc(u.email)}</dd></div>
                            ${u.role === 'applicant' ? `<div><dt>Специальность КМПО</dt><dd>${esc(u.preferred_specialty_display || 'Не выбрана')}</dd></div>` : ''}
                            ${u.role === 'college' ? `<div><dt>Колледж</dt><dd>${esc(u.college_name || 'КМПО')} (${esc(u.college_status)})</dd></div>` : ''}
                        </dl>
                        ${u.role === 'applicant' ? `
                            <form class="account-form" id="pref-spec-form">
                                <div class="form-field">
                                    <label for="pref-spec">Моя специальность в КМПО РАНХиГС</label>
                                    <select id="pref-spec">
                                        <option value="">Не выбрана</option>
                                        ${m.specialty_groups.map((g) => `
                                            <optgroup label="${esc(g.label)}">
                                                ${g.items.map((sp) => `<option value="${esc(sp.value)}" ${u.preferred_specialty === sp.value ? 'selected' : ''}>${esc(sp.label)}</option>`).join('')}
                                            </optgroup>
                                        `).join('')}
                                    </select>
                                </div>
                                <button class="button button-primary" type="submit">Сохранить специальность</button>
                            </form>
                        ` : ''}
                        <button class="button button-outline" type="button" id="logout-btn">Выйти из аккаунта</button>
                    </section>
                    <section class="surface-panel workspace-card profile-shortcuts">
                        <h2>Мой аккаунт</h2>
                        ${u.role === 'applicant' ? `
                            <a href="#/applications">${icon('inbox')}Мои отклики</a>
                            <a href="#/saved">${icon('bookmark')}Избранное</a>
                        ` : ''}
                        ${(u.role === 'college' || u.is_superuser) ? `
                            <a href="#/college">${icon('school')}Кабинет колледжа</a>
                            <a href="#/college/new">${icon('add')}Добавить стажировку</a>
                        ` : ''}
                        <a href="#/">${icon('search')}Каталог стажировок</a>
                    </section>
                </div>
            </main>
        `;

        document.getElementById('pref-spec-form')?.addEventListener('submit', async (e) => {
            e.preventDefault();
            try {
                const res = await apiFetch('/api/auth/me/', {
                    method: 'PATCH',
                    body: JSON.stringify({ preferred_specialty: document.getElementById('pref-spec').value }),
                });
                state.user = res.user;
                showToast('Специальность сохранена');
                renderProfile();
            } catch (err) {
                showToast(err.message, true);
            }
        });

        document.getElementById('logout-btn').addEventListener('click', async () => {
            try { await apiFetch('/api/auth/logout/', { method: 'POST' }); } catch {}
            setToken('');
            state.user = null;
            window.location.hash = '#/';
        });
    }

    async function renderSaved() {
        renderHeader();
        if (!state.user) { window.location.hash = '#/login'; return; }
        rootEl.innerHTML = '<div class="spa-loading">Загрузка избранного…</div>';
        const data = await apiFetch('/api/saved/');
        const appliedSet = new Set(data.applied_ids || []);

        rootEl.innerHTML = `
            <main class="workspace-width workspace-main">
                ${studentTabsHtml('saved')}
                <section class="workspace-heading">
                    <div><h1>Избранное</h1><p>Сохранённые стажировки, к которым можно вернуться позже.</p></div>
                    <a class="button button-primary" href="#/">Каталог стажировок</a>
                </section>
                <div class="workspace-list">
                    ${data.items.length ? data.items.map((item) => {
                        const safeUrl = safeExternalUrl(item.source_url);
                        return `
                            <article class="surface-panel workspace-card">
                                <div class="workspace-card-heading">
                                    <div>
                                        <h2><a href="#/internship/${item.id}">${esc(item.title)}</a></h2>
                                        <p>${esc(item.company_name)}${item.city ? ` · ${esc(item.city)}` : ''} · ${esc(item.specialty_display)}</p>
                                    </div>
                                    <span class="status-chip">${esc(item.salary_display)}</span>
                                </div>
                                <div class="workspace-card-actions">
                                    ${safeUrl ? `
                                        <button class="button button-primary external-apply-btn" type="button" data-go-id="${item.id}" data-go-url="${esc(safeUrl)}">
                                            ${appliedSet.has(item.id) ? `Открыть снова на ${esc(item.source_name)}` : `Откликнуться на ${esc(item.source_name)}`} ${icon('open_in_new')}
                                        </button>
                                    ` : `<a class="button button-primary" href="#/internship/${item.id}">Подробнее</a>`}
                                    <button class="button button-outline" type="button" data-unsave-id="${item.id}">Убрать из избранного</button>
                                </div>
                            </article>
                        `;
                    }).join('') : `<div class="empty-state">${icon('bookmark')}<h3>В избранном пока пусто</h3></div>`}
                </div>
            </main>
        `;
        bindCardActions();
        rootEl.querySelectorAll('[data-unsave-id]').forEach((btn) => {
            btn.addEventListener('click', async () => {
                await apiFetch(`/api/saved/${btn.dataset.unsaveId}/toggle/`, { method: 'POST' });
                renderSaved();
            });
        });
    }

    async function renderApplications() {
        renderHeader();
        if (!state.user) { window.location.hash = '#/login'; return; }
        rootEl.innerHTML = '<div class="spa-loading">Загрузка откликов…</div>';
        const data = await apiFetch('/api/applications/');
        const statuses = state.meta.application_statuses;

        rootEl.innerHTML = `
            <main class="workspace-width workspace-main">
                ${studentTabsHtml('applications')}
                <section class="workspace-heading">
                    <div><h1>Мои отклики</h1><p>История переходов на сайты работодателей и личный трекер статуса.</p></div>
                    <a class="button button-primary" href="#/">Каталог стажировок</a>
                </section>
                <div class="workspace-list">
                    ${data.items.length ? data.items.map((app) => {
                        const item = app.internship;
                        const safeUrl = safeExternalUrl(item.source_url);
                        return `
                            <article class="surface-panel workspace-card">
                                <div class="workspace-card-heading">
                                    <div>
                                        <h2><a href="#/internship/${item.id}">${esc(item.title)}</a></h2>
                                        <p>${esc(item.company_name)}${item.city ? ` · ${esc(item.city)}` : ''} · ${esc(item.source_name)}</p>
                                    </div>
                                    <span class="status-chip">${esc(app.status_display)}</span>
                                </div>
                                <form class="application-decision-form" data-app-id="${app.id}">
                                    <div class="form-field">
                                        <label>Статус отклика</label>
                                        <select name="status">
                                            ${statuses.map((s) => `<option value="${esc(s.value)}" ${app.status === s.value ? 'selected' : ''}>${esc(s.label)}</option>`).join('')}
                                        </select>
                                    </div>
                                    <div class="form-field">
                                        <label>Личная заметка</label>
                                        <input type="text" name="student_note" value="${esc(app.student_note)}" placeholder="Например: отправил отклик на hh.ru">
                                    </div>
                                    <div class="workspace-card-actions">
                                        <button class="button button-outline" type="submit">Сохранить статус</button>
                                        ${safeUrl ? `<button class="button button-primary external-apply-btn" type="button" data-go-id="${item.id}" data-go-url="${esc(safeUrl)}">Открыть на ${esc(item.source_name)} ${icon('open_in_new')}</button>` : ''}
                                        <button class="button button-text button-danger" type="button" data-del-app="${app.id}">Удалить</button>
                                    </div>
                                </form>
                            </article>
                        `;
                    }).join('') : `<div class="empty-state">${icon('inbox')}<h3>Переходов и откликов пока нет</h3></div>`}
                </div>
            </main>
        `;

        bindCardActions();
        rootEl.querySelectorAll('form[data-app-id]').forEach((form) => {
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                await apiFetch(`/api/applications/${form.dataset.appId}/`, {
                    method: 'PATCH',
                    body: JSON.stringify({
                        status: form.elements.status.value,
                        student_note: form.elements.student_note.value,
                    }),
                });
                showToast('Статус обновлён');
                renderApplications();
            });
        });
        rootEl.querySelectorAll('[data-del-app]').forEach((btn) => {
            btn.addEventListener('click', async () => {
                await apiFetch(`/api/applications/${btn.dataset.delApp}/`, { method: 'DELETE' });
                showToast('Удалено');
                renderApplications();
            });
        });
    }

    async function renderCollegeDashboard() {
        renderHeader();
        if (!state.user) { window.location.hash = '#/login'; return; }
        rootEl.innerHTML = '<div class="spa-loading">Загрузка кабинета колледжа…</div>';
        try {
            const data = await apiFetch(`/api/college/dashboard/?tab=${encodeURIComponent(state.collegeTab)}`);
            const c = data.counts;

            rootEl.innerHTML = `
                <main class="workspace-width workspace-main">
                    <section class="workspace-heading">
                        <div>
                            <h1>Кабинет колледжа</h1>
                            <p>${esc(data.college_profile.college_name)} · ${esc(data.college_profile.position)}</p>
                        </div>
                        <div class="workspace-card-actions">
                            <a class="button button-primary" href="#/college/new">${icon('add')} Добавить стажировку</a>
                            <button class="button button-outline" type="button" id="run-parse-all">${icon('sync')} Запустить автопарсинг</button>
                        </div>
                    </section>

                    <div class="funnel-tabs">
                        <button type="button" class="funnel-tab ${state.collegeTab === 'college' ? 'is-active' : ''}" data-ctab="college">Добавлено колледжем <span class="funnel-count">${c.college}</span></button>
                        <button type="button" class="funnel-tab ${state.collegeTab === 'parsed' ? 'is-active' : ''}" data-ctab="parsed">Автопарсинг <span class="funnel-count">${c.parsed}</span></button>
                        <button type="button" class="funnel-tab ${state.collegeTab === 'practice_approved' ? 'is-active' : ''}" data-ctab="practice_approved">Для практики <span class="funnel-count">${c.practice_approved}</span></button>
                        <button type="button" class="funnel-tab ${state.collegeTab === 'unpublished' ? 'is-active' : ''}" data-ctab="unpublished">Скрытые <span class="funnel-count">${c.unpublished}</span></button>
                    </div>

                    <div class="workspace-list">
                        ${data.items.length ? data.items.map((item) => `
                            <article class="surface-panel workspace-card">
                                <div class="workspace-card-heading">
                                    <div>
                                        <h3><a href="#/internship/${item.id}">${esc(item.title)}</a></h3>
                                        <p>${esc(item.company_name)}${item.city ? ` · ${esc(item.city)}` : ''} · ${esc(item.specialty_display)}</p>
                                    </div>
                                    <span class="source-pill ${item.origin === 'college' ? 'is-college' : ''}">${esc(item.source_name)}</span>
                                </div>
                                <dl class="account-details candidate-details">
                                    <div><dt>Отделение</dt><dd>${esc(item.department_display)}</dd></div>
                                    <div><dt>Оплата</dt><dd>${esc(item.salary_display)}</dd></div>
                                    <div><dt>Переходов</dt><dd>${item.clicks_count}</dd></div>
                                    <div><dt>Практика</dt><dd>${esc(item.practice_status_display)}</dd></div>
                                </dl>
                                <form class="application-decision-form" data-practice-id="${item.id}">
                                    <div class="form-field">
                                        <label>Комментарий по практике</label>
                                        <input type="text" name="comment" value="${esc(item.practice_comment)}" placeholder="Например: подходит для ПМ.02">
                                    </div>
                                    <div class="workspace-card-actions">
                                        <button class="button button-primary" type="submit" data-pstatus="approved">Подтвердить практику</button>
                                        <button class="button button-outline" type="submit" data-pstatus="rejected">Отклонить практику</button>
                                    </div>
                                </form>
                                <div class="workspace-card-actions">
                                    <a class="button button-outline" href="#/college/edit/${item.id}">Редактировать</a>
                                    <button class="button button-outline" type="button" data-toggle-pub="${item.id}" data-pub-next="${!item.is_published}">
                                        ${item.is_published ? 'Скрыть' : 'Опубликовать'}
                                    </button>
                                    <button class="button button-text button-danger" type="button" data-del-intern="${item.id}">Удалить</button>
                                </div>
                            </article>
                        `).join('') : `<div class="empty-state">${icon('school')}<h3>В этом разделе стажировок нет</h3></div>`}
                    </div>

                    <section class="surface-panel workspace-card parser-status-panel">
                        <h2>Последние запуски автопарсинга</h2>
                        <div class="parser-runs-list">
                            ${data.recent_runs.map((r) => `
                                <div class="parser-run-row">
                                    <strong>${esc(r.source_name)}</strong>
                                    <span>Найдено: ${r.fetched_count}</span>
                                    <span>Новых: +${r.saved_count}</span>
                                    <span>Обновлено: ${r.updated_count}</span>
                                    <span>Отсеяно: ${r.filtered_out_count}</span>
                                    <span class="status-chip">${esc(r.status_display)}</span>
                                </div>
                            `).join('')}
                        </div>
                        <h3>Настроенные сайты-источники</h3>
                        <div class="sources-grid">
                            ${data.known_sources.map((src) => `
                                <div class="source-status-item">
                                    <div><strong>${esc(src.name)}</strong><p class="muted-note">${esc(src.note)}</p></div>
                                    ${src.enabled ? `<button class="button button-outline" type="button" data-parse-src="${esc(src.key)}">Обновить</button>` : '<span class="status-chip">Отключён</span>'}
                                </div>
                            `).join('')}
                        </div>
                    </section>
                </main>
            `;

            rootEl.querySelectorAll('[data-ctab]').forEach((btn) => {
                btn.addEventListener('click', () => {
                    state.collegeTab = btn.dataset.ctab;
                    renderCollegeDashboard();
                });
            });

            const runParse = async (sourceKey = '') => {
                showToast('Запуск автопарсинга…');
                try {
                    const res = await apiFetch('/api/college/parse/', {
                        method: 'POST',
                        body: JSON.stringify({ source_key: sourceKey }),
                    });
                    showToast(`Готово: новых ${res.saved}, обновлено ${res.updated}, отсеяно ${res.filtered_out}`);
                    state.collegeTab = 'parsed';
                    renderCollegeDashboard();
                } catch (err) {
                    showToast(err.message, true);
                }
            };
            document.getElementById('run-parse-all').addEventListener('click', () => runParse(''));
            rootEl.querySelectorAll('[data-parse-src]').forEach((btn) => {
                btn.addEventListener('click', () => runParse(btn.dataset.parseSrc));
            });

            rootEl.querySelectorAll('form[data-practice-id]').forEach((form) => {
                form.addEventListener('submit', async (e) => {
                    e.preventDefault();
                    const status = e.submitter?.dataset?.pstatus || 'approved';
                    await apiFetch(`/api/college/internships/${form.dataset.practiceId}/practice/`, {
                        method: 'POST',
                        body: JSON.stringify({ status, comment: form.elements.comment.value }),
                    });
                    showToast('Статус практики обновлён');
                    renderCollegeDashboard();
                });
            });

            rootEl.querySelectorAll('[data-toggle-pub]').forEach((btn) => {
                btn.addEventListener('click', async () => {
                    await apiFetch(`/api/college/internships/${btn.dataset.togglePub}/`, {
                        method: 'PATCH',
                        body: JSON.stringify({ is_published: btn.dataset.pubNext === 'true' }),
                    });
                    showToast('Публикация обновлена');
                    renderCollegeDashboard();
                });
            });

            rootEl.querySelectorAll('[data-del-intern]').forEach((btn) => {
                btn.addEventListener('click', async () => {
                    if (!confirm('Удалить эту стажировку?')) return;
                    await apiFetch(`/api/college/internships/${btn.dataset.delIntern}/`, { method: 'DELETE' });
                    showToast('Удалено');
                    renderCollegeDashboard();
                });
            });
        } catch (err) {
            rootEl.innerHTML = `<main class="workspace-width workspace-main"><div class="empty-state"><h3>Ошибка доступа</h3><p>${esc(err.message)}</p></div></main>`;
        }
    }

    async function renderCollegeEditor(editId = null) {
        renderHeader();
        if (!state.user) { window.location.hash = '#/login'; return; }
        let existing = null;
        if (editId) {
            const res = await apiFetch(`/api/internships/${editId}/`);
            existing = res.item;
        }
        const m = state.meta;
        const v = existing || {
            title: '', company_name: '', specialty: '', source_url: '', source_name: 'Колледж КМПО',
            city: 'Москва', work_format: '', schedule: '', duration: '', minimum_course: '',
            salary: '', salary_to: '', skills: [], requirements: '', conditions: '',
            practice_status: 'approved', practice_documents: true,
        };

        rootEl.innerHTML = `
            <main class="workspace-width workspace-main">
                <section class="surface-panel editor-panel">
                    <h1>${editId ? 'Редактирование стажировки' : 'Новая стажировка от колледжа'}</h1>
                    <form class="account-form editor-form" id="college-editor-form">
                        <div class="form-field"><label>Название стажировки</label><input name="title" required value="${esc(v.title)}"></div>
                        <div class="form-field"><label>Компания / организация</label><input name="company_name" required value="${esc(v.company_name)}"></div>
                        <div class="form-field">
                            <label>Специальность КМПО РАНХиГС</label>
                            <select name="specialty" required>
                                <option value="">Выберите специальность</option>
                                ${m.specialty_groups.map((g) => `
                                    <optgroup label="${esc(g.label)}">
                                        ${g.items.map((sp) => `<option value="${esc(sp.value)}" ${v.specialty === sp.value ? 'selected' : ''}>${esc(sp.label)}</option>`).join('')}
                                    </optgroup>
                                `).join('')}
                            </select>
                        </div>
                        <div class="form-field"><label>Ссылка на сайт отклика (необязательно)</label><input type="url" name="source_url" value="${esc(v.source_url)}" placeholder="https://..."></div>
                        <div class="form-field">
                            <label>Город</label>
                            <select name="city">
                                <option value="">Не указан</option>
                                ${m.cities.map((c) => `<option value="${esc(c)}" ${v.city === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}
                            </select>
                        </div>
                        <div class="form-field">
                            <label>Формат работы</label>
                            <select name="work_format">
                                <option value="">Не указан</option>
                                ${m.work_formats.map((wf) => `<option value="${esc(wf.value)}" ${v.work_format === wf.value ? 'selected' : ''}>${esc(wf.label)}</option>`).join('')}
                            </select>
                        </div>
                        <div class="form-field">
                            <label>График работы</label>
                            <select name="schedule">
                                <option value="">Не указан</option>
                                ${m.schedules.map((sc) => `<option value="${esc(sc.value)}" ${v.schedule === sc.value ? 'selected' : ''}>${esc(sc.label)}</option>`).join('')}
                            </select>
                        </div>
                        <div class="form-field"><label>Зарплата от (₽, 0 — без оплаты)</label><input type="number" name="salary" value="${v.salary ?? ''}"></div>
                        <div class="form-field"><label>Ключевые навыки (через запятую)</label><input name="skills" value="${esc((v.skills || []).join(', '))}"></div>
                        <div class="form-field"><label>Требования</label><textarea name="requirements" rows="3">${esc(v.requirements)}</textarea></div>
                        <div class="form-field"><label>Условия и контакты</label><textarea name="conditions" rows="3">${esc(v.conditions)}</textarea></div>
                        <div class="checkbox-field"><label><input type="checkbox" name="practice_approved" ${v.practice_status === 'approved' ? 'checked' : ''}> Подтверждено для производственной практики КМПО</label></div>
                        <div class="checkbox-field"><label><input type="checkbox" name="practice_documents" ${v.practice_documents ? 'checked' : ''}> Оформляется договор и документы для практики</label></div>
                        <div class="form-actions">
                            <button class="button button-primary" type="submit">${editId ? 'Сохранить изменения' : 'Опубликовать стажировку'}</button>
                            <a class="button button-outline" href="#/college">Отмена</a>
                        </div>
                    </form>
                </section>
            </main>
        `;

        document.getElementById('college-editor-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const fd = new FormData(e.currentTarget);
            const payload = {
                title: fd.get('title'),
                company_name: fd.get('company_name'),
                specialty: fd.get('specialty'),
                source_url: fd.get('source_url'),
                source_name: existing ? existing.source_name : 'Колледж КМПО',
                city: fd.get('city'),
                work_format: fd.get('work_format'),
                schedule: fd.get('schedule'),
                salary: fd.get('salary') === '' ? '' : Number(fd.get('salary')),
                skills: fd.get('skills'),
                requirements: fd.get('requirements'),
                conditions: fd.get('conditions'),
                practice_approved: e.currentTarget.elements.practice_approved.checked,
                practice_documents: e.currentTarget.elements.practice_documents.checked,
            };
            try {
                if (editId) {
                    await apiFetch(`/api/college/internships/${editId}/`, { method: 'PATCH', body: JSON.stringify(payload) });
                    showToast('Стажировка обновлена');
                } else {
                    await apiFetch('/api/college/internships/', { method: 'POST', body: JSON.stringify(payload) });
                    showToast('Стажировка добавлена');
                }
                window.location.hash = '#/college';
            } catch (err) {
                showToast(err.message, true);
            }
        });
    }

    async function routeDispatch() {
        const route = parseRoute();
        if (route.name === 'home') return loadAndRenderCatalog();
        if (route.name === 'detail') return renderDetail(route.id);
        if (route.name === 'login') return renderLogin();
        if (route.name === 'register') return renderRegister();
        if (route.name === 'profile') return renderProfile();
        if (route.name === 'saved') return renderSaved();
        if (route.name === 'applications') return renderApplications();
        if (route.name === 'college') return renderCollegeDashboard();
        if (route.name === 'college_new') return renderCollegeEditor(null);
        if (route.name === 'college_edit') return renderCollegeEditor(route.id);
    }

    async function bootstrap() {
        try {
            state.meta = await apiFetch('/api/meta/');
            if (state.token) {
                try {
                    const me = await apiFetch('/api/auth/me/');
                    state.user = me.user;
                } catch {
                    setToken('');
                    state.user = null;
                }
            }
        } catch (err) {
            renderHeader();
            rootEl.innerHTML = `<div class="workspace-width"><div class="empty-state"><h3>Сервер API недоступен</h3><p>${esc(err.message)}</p></div></div>`;
            return;
        }
        window.addEventListener('hashchange', routeDispatch);
        routeDispatch();
    }

    bootstrap();
})();
