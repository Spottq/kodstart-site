(() => {
    let activePopover = null;
    let activeTrigger = null;

    function closePopover() {
        if (activePopover) {
            activePopover.remove();
            activePopover = null;
        }
        if (activeTrigger) {
            activeTrigger.setAttribute('aria-expanded', 'false');
            activeTrigger = null;
        }
    }

    function positionPopover(panel, trigger) {
        const rect = trigger.getBoundingClientRect();
        const gap = 6;
        const margin = 12;

        if (rect.bottom < 0 || rect.top > window.innerHeight) {
            closePopover();
            return;
        }

        const capWidth = panel.dataset.wide === '1'
            ? 580
            : (panel.dataset.city === '1' ? 380 : 420);
        const maxAllowedWidth = Math.max(200, window.innerWidth - margin * 2);
        const isMobileWide = window.innerWidth < 600 && (panel.dataset.wide === '1' || panel.dataset.city === '1');
        if (isMobileWide) {
            panel.style.minWidth = `${maxAllowedWidth}px`;
            panel.style.maxWidth = `${maxAllowedWidth}px`;
            panel.style.width = `${maxAllowedWidth}px`;
            panel.style.left = `${margin}px`;
        } else {
            panel.style.minWidth = `${Math.min(Math.round(rect.width), maxAllowedWidth)}px`;
            panel.style.maxWidth = `${Math.min(capWidth, maxAllowedWidth)}px`;
            panel.style.width = 'max-content';

            const measuredWidth = Math.ceil(panel.getBoundingClientRect().width);
            const left = Math.max(margin, Math.min(rect.left, window.innerWidth - measuredWidth - margin));
            panel.style.left = `${left}px`;
        }

        const spaceBelow = Math.floor(window.innerHeight - rect.bottom - gap - margin);
        const spaceAbove = Math.floor(rect.top - gap - margin);
        const openAbove = spaceBelow < 240 && spaceAbove > spaceBelow;
        const availableHeight = Math.max(
            160,
            Math.min(Math.floor(window.innerHeight * 0.72), openAbove ? spaceAbove : spaceBelow)
        );
        panel.style.maxHeight = `${availableHeight}px`;

        const actualHeight = Math.min(Math.ceil(panel.getBoundingClientRect().height), availableHeight);
        if (openAbove) {
            panel.style.top = `${Math.max(margin, Math.floor(rect.top - actualHeight - gap))}px`;
        } else {
            panel.style.top = `${Math.floor(rect.bottom + gap)}px`;
        }
    }

    function openPopover(trigger, buildPanelFn) {
        if (activeTrigger === trigger) {
            closePopover();
            return;
        }
        closePopover();

        const panel = buildPanelFn();
        document.body.appendChild(panel);
        trigger.setAttribute('aria-expanded', 'true');
        activePopover = panel;
        activeTrigger = trigger;
        positionPopover(panel, trigger);
    }

    document.addEventListener('click', (event) => {
        if (!activePopover) return;
        if (activePopover.contains(event.target) || activeTrigger?.contains(event.target)) return;
        closePopover();
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && activePopover) {
            const tr = activeTrigger;
            closePopover();
            tr?.focus();
        }
    });

    window.addEventListener('resize', () => {
        if (activePopover && activeTrigger) {
            positionPopover(activePopover, activeTrigger);
        }
    });

    window.addEventListener('scroll', (event) => {
        if (!activePopover || !activeTrigger) return;
        if (event.target === activePopover || activePopover.contains(event.target)) return;
        positionPopover(activePopover, activeTrigger);
    }, true);

    function enhanceSelect(select) {
        if (!select || select.dataset.cselectReady === '1') return;
        let wrapper = select.closest('.select-field');
        if (!wrapper) {
            wrapper = document.createElement('div');
            wrapper.className = 'select-field';
            select.parentNode.insertBefore(wrapper, select);
            wrapper.appendChild(select);
        }
        if (wrapper.classList.contains('is-enhanced')) return;

        select.dataset.cselectReady = '1';
        wrapper.classList.add('is-enhanced');
        select.tabIndex = -1;
        select.setAttribute('aria-hidden', 'true');

        if (select.required) {
            select.required = false;
            select.dataset.cselectRequired = '1';
        }

        const trigger = document.createElement('button');
        trigger.type = 'button';
        trigger.className = 'cselect-trigger';
        trigger.setAttribute('aria-haspopup', 'listbox');
        trigger.setAttribute('aria-expanded', 'false');

        const textSpan = document.createElement('span');
        textSpan.className = 'cselect-trigger-text';
        const arrowSpan = document.createElement('span');
        arrowSpan.className = 'material-symbols-outlined';
        arrowSpan.setAttribute('aria-hidden', 'true');
        arrowSpan.textContent = 'expand_more';
        trigger.append(textSpan, arrowSpan);
        wrapper.appendChild(trigger);

        if (select.id) {
            const scope = select.closest('.filter-field, .form-field') || document;
            const label = scope.querySelector(`label[for="${select.id}"]`);
            if (label && label.dataset.cselectBound !== '1') {
                label.dataset.cselectBound = '1';
                label.addEventListener('click', (event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    trigger.click();
                    trigger.focus();
                });
            }
        }

        const form = select.form;
        if (form && form.dataset.cselectValidation !== '1') {
            form.dataset.cselectValidation = '1';
            form.addEventListener('submit', (event) => {
                const invalidSelect = Array.from(form.querySelectorAll('select[data-cselect-required="1"]'))
                    .find((s) => !s.value);
                if (!invalidSelect) return;
                event.preventDefault();
                event.stopImmediatePropagation();
                const invalidTrigger = invalidSelect.closest('.select-field')?.querySelector('.cselect-trigger');
                if (invalidTrigger) {
                    invalidTrigger.setAttribute('aria-invalid', 'true');
                    invalidTrigger.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    invalidTrigger.focus();
                    invalidTrigger.click();
                }
            });
        }

        const syncTriggerText = () => {
            const selectedOpt = select.options[select.selectedIndex];
            textSpan.textContent = selectedOpt ? selectedOpt.textContent.trim() : '';
            if (select.value) {
                trigger.removeAttribute('aria-invalid');
            }
        };
        syncTriggerText();
        select.addEventListener('change', syncTriggerText);

        trigger.addEventListener('click', () => {
            openPopover(trigger, () => {
                const panel = document.createElement('div');
                panel.className = 'cselect-panel';
                panel.setAttribute('role', 'listbox');

                const allOptions = Array.from(select.querySelectorAll('option'));
                const hasOptgroups = Boolean(select.querySelector('optgroup'));
                const hasLongOption = allOptions.some((opt) => opt.textContent.trim().length > 34);
                if (hasOptgroups || hasLongOption) {
                    panel.dataset.wide = '1';
                }

                const isSpecialty = (
                    select.id === 'specialty'
                    || select.id === 'f-specialty'
                    || select.id === 'id_specialty'
                    || select.id === 'pref-spec'
                    || select.id === 'id_preferred_specialty'
                    || select.name === 'specialty'
                    || select.name === 'preferred_specialty'
                );
                const isCity = (select.name === 'city' || select.id === 'id_city');
                const isSearchable = isSpecialty || isCity || allOptions.length >= 10;

                const list = document.createElement('div');
                list.className = 'cselect-list';

                const optionRows = [];
                const groupEntries = [];

                const addOptionButton = (opt, groupLabelText = '', groupEntry = null) => {
                    const btn = document.createElement('button');
                    btn.type = 'button';
                    const isSelected = opt.value === select.value;
                    btn.className = `cselect-option${isSelected ? ' is-selected' : ''}`;
                    btn.setAttribute('role', 'option');
                    btn.setAttribute('aria-selected', String(isSelected));

                    const labelSpan = document.createElement('span');
                    const optText = opt.textContent.trim();
                    labelSpan.textContent = optText;
                    btn.appendChild(labelSpan);

                    if (isSelected) {
                        const check = document.createElement('span');
                        check.className = 'material-symbols-outlined cselect-check';
                        check.setAttribute('aria-hidden', 'true');
                        check.textContent = 'check';
                        btn.appendChild(check);
                    }

                    btn.addEventListener('click', () => {
                        select.value = opt.value;
                        syncTriggerText();
                        select.dispatchEvent(new Event('change', { bubbles: true }));
                        closePopover();
                    });
                    list.appendChild(btn);

                    const row = {
                        opt,
                        btn,
                        searchText: `${opt.value} ${optText} ${groupLabelText}`.toLowerCase(),
                    };
                    optionRows.push(row);
                    if (groupEntry) {
                        groupEntry.rows.push(row);
                    }
                };

                Array.from(select.children).forEach((child) => {
                    if (child.tagName === 'OPTGROUP') {
                        const grp = document.createElement('div');
                        grp.className = 'cselect-group-label';
                        grp.textContent = child.label;
                        list.appendChild(grp);
                        const groupEntry = { grpEl: grp, rows: [] };
                        groupEntries.push(groupEntry);
                        Array.from(child.children).forEach((opt) => {
                            if (opt.tagName === 'OPTION') {
                                addOptionButton(opt, child.label, groupEntry);
                            }
                        });
                    } else if (child.tagName === 'OPTION') {
                        addOptionButton(child);
                    }
                });

                if (isSearchable) {
                    const searchWrap = document.createElement('div');
                    searchWrap.className = 'cselect-search';
                    const searchIcon = document.createElement('span');
                    searchIcon.className = 'material-symbols-outlined';
                    searchIcon.setAttribute('aria-hidden', 'true');
                    searchIcon.textContent = 'search';
                    const searchInput = document.createElement('input');
                    searchInput.type = 'search';
                    searchInput.placeholder = isSpecialty
                        ? 'Поиск специальности или кода…'
                        : (isCity ? 'Поиск города…' : 'Поиск…');
                    searchInput.autocomplete = 'off';
                    searchWrap.append(searchIcon, searchInput);

                    const emptyMsg = document.createElement('div');
                    emptyMsg.className = 'cselect-empty';
                    emptyMsg.textContent = isSpecialty
                        ? 'Специальности не найдены'
                        : (isCity ? 'Города не найдены' : 'Ничего не найдено');
                    emptyMsg.hidden = true;
                    list.appendChild(emptyMsg);

                    searchInput.addEventListener('input', () => {
                        const q = searchInput.value.trim().toLowerCase();
                        let visibleCount = 0;

                        optionRows.forEach((row) => {
                            const match = !q
                                ? true
                                : (row.opt.value !== '' && row.searchText.includes(q));
                            row.btn.hidden = !match;
                            if (match) visibleCount += 1;
                        });

                        groupEntries.forEach(({ grpEl, rows }) => {
                            const hasVisible = rows.some((r) => !r.btn.hidden);
                            grpEl.hidden = !hasVisible;
                        });

                        emptyMsg.hidden = visibleCount > 0;
                        positionPopover(panel, trigger);
                    });

                    searchInput.addEventListener('keydown', (event) => {
                        if (event.key !== 'Enter') return;
                        event.preventDefault();
                        const q = searchInput.value.trim();
                        const firstVisible = optionRows.find(
                            (row) => !row.btn.hidden && (!q || row.opt.value !== '')
                        );
                        if (firstVisible) firstVisible.btn.click();
                    });

                    panel.append(searchWrap, list);
                    setTimeout(() => searchInput.focus({ preventScroll: true }), 0);
                } else {
                    panel.appendChild(list);
                }

                return panel;
            });
        });
    }

    function enhanceCityDropdown(container, options = {}) {
        if (!container || container.dataset.enhanced === '1') return;
        container.dataset.enhanced = '1';

        const trigger = container.querySelector('.cselect-trigger');
        const textSpan = container.querySelector('.cselect-trigger-text');
        if (!trigger || !textSpan) return;

        // В Django внутри контейнера есть реальные чекбоксы input[name="city"]; в SPA передаём options.cities
        const nativeCheckboxes = Array.from(container.querySelectorAll('input[type="checkbox"][name="city"]'));
        const cities = nativeCheckboxes.length
            ? nativeCheckboxes.map((cb) => cb.value)
            : (options.cities || []);
        const selected = new Set(
            nativeCheckboxes.length
                ? nativeCheckboxes.filter((cb) => cb.checked).map((cb) => cb.value)
                : (options.selectedCities || [])
        );

        const syncState = () => {
            const arr = cities.filter((c) => selected.has(c));
            if (arr.length > 1) {
                textSpan.textContent = `Выбрано ${arr.length}`;
            } else if (arr.length === 1) {
                textSpan.textContent = arr[0];
            } else {
                textSpan.textContent = 'Все города';
            }
            nativeCheckboxes.forEach((cb) => {
                cb.checked = selected.has(cb.value);
            });
            if (typeof options.onCitiesChange === 'function') {
                options.onCitiesChange(arr);
            }
        };
        syncState();

        trigger.addEventListener('click', () => {
            openPopover(trigger, () => {
                const panel = document.createElement('div');
                panel.className = 'cselect-panel';
                panel.dataset.city = '1';

                const searchWrap = document.createElement('div');
                searchWrap.className = 'cselect-search';
                const searchIcon = document.createElement('span');
                searchIcon.className = 'material-symbols-outlined';
                searchIcon.setAttribute('aria-hidden', 'true');
                searchIcon.textContent = 'search';
                const searchInput = document.createElement('input');
                searchInput.type = 'search';
                searchInput.placeholder = 'Поиск города…';
                searchInput.autocomplete = 'off';
                searchWrap.append(searchIcon, searchInput);

                const list = document.createElement('div');
                list.className = 'cselect-list';

                const emptyMsg = document.createElement('div');
                emptyMsg.className = 'cselect-empty';
                emptyMsg.textContent = 'Города не найдены';
                emptyMsg.hidden = true;

                const footer = document.createElement('div');
                footer.className = 'cselect-footer';
                const countEl = document.createElement('span');
                const clearBtn = document.createElement('button');
                clearBtn.type = 'button';
                clearBtn.className = 'cselect-clear-btn';
                clearBtn.textContent = 'Очистить';
                footer.append(countEl, clearBtn);

                const updateFooter = () => {
                    countEl.textContent = `Выбрано: ${selected.size}`;
                    clearBtn.disabled = selected.size === 0;
                };
                updateFooter();

                const optionRows = cities.map((city) => {
                    const row = document.createElement('label');
                    row.className = 'cselect-option cselect-city-option';
                    const cb = document.createElement('input');
                    cb.type = 'checkbox';
                    cb.className = 'cselect-checkbox';
                    cb.checked = selected.has(city);
                    const label = document.createElement('span');
                    label.textContent = city;

                    cb.addEventListener('change', () => {
                        if (cb.checked) selected.add(city);
                        else selected.delete(city);
                        syncState();
                        updateFooter();
                    });

                    row.append(cb, label);
                    list.appendChild(row);
                    return { city: city.toLowerCase(), row, cb };
                });
                list.appendChild(emptyMsg);

                searchInput.addEventListener('input', () => {
                    const q = searchInput.value.trim().toLowerCase();
                    let visible = 0;
                    optionRows.forEach(({ city, row }) => {
                        const match = !q || city.includes(q);
                        row.hidden = !match;
                        if (match) visible += 1;
                    });
                    emptyMsg.hidden = visible > 0;
                    positionPopover(panel, trigger);
                });

                clearBtn.addEventListener('click', () => {
                    selected.clear();
                    optionRows.forEach(({ cb }) => { cb.checked = false; });
                    syncState();
                    updateFooter();
                });

                panel.append(searchWrap, list, footer);
                setTimeout(() => searchInput.focus({ preventScroll: true }), 0);
                return panel;
            });
        });
    }

    function bindTextareaAutoGrow(textarea) {
        if (!textarea || textarea.dataset.autogrowBound === '1') return;
        textarea.dataset.autogrowBound = '1';
        const resize = () => {
            textarea.style.height = 'auto';
            const nextHeight = Math.min(Math.max(textarea.scrollHeight + 4, 152), 420);
            textarea.style.height = `${nextHeight}px`;
        };
        resize();
        textarea.addEventListener('input', resize);
    }

    window.initCustomSelects = (rootEl = document) => {
        closePopover();
        rootEl.querySelectorAll('.form-field select, .select-field select').forEach(enhanceSelect);
        rootEl.querySelectorAll('.form-field textarea').forEach(bindTextareaAutoGrow);
    };

    window.initCustomFilters = (rootEl = document, options = {}) => {
        closePopover();
        rootEl.querySelectorAll('.filters .select-field select').forEach(enhanceSelect);
        rootEl.querySelectorAll('.city-dropdown-field').forEach((el) => enhanceCityDropdown(el, options));
    };

    document.addEventListener('DOMContentLoaded', () => {
        if (!document.getElementById('app-root')) {
            if (document.getElementById('catalog-filters')) {
                window.initCustomFilters(document);
            }
            window.initCustomSelects(document);
        }
    });
})();
