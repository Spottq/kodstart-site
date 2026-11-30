const cityDialog = document.querySelector('#city-dialog');
const cityTrigger = document.querySelector('.city-trigger');

if (cityDialog && cityTrigger) {
    const cityInputs = Array.from(cityDialog.querySelectorAll('input[name="city"]'));
    const cityCount = cityDialog.querySelector('.city-count');
    const clearCities = cityDialog.querySelector('.city-clear');
    const confirmCity = cityDialog.querySelector('.city-confirm');
    const cityOptions = cityDialog.querySelector('.city-options');
    const citySearch = cityDialog.querySelector('#city-search');
    const cityEmpty = cityDialog.querySelector('.city-empty');
    let initialCitySelection = [];

    function normalizeCity(text) {
        return text.toLocaleLowerCase('ru').replaceAll('ё', 'е');
    }

    function updateCityCount() {
        const count = cityInputs.filter((input) => input.checked).length;
        if (cityCount) cityCount.textContent = 'Выбрано ' + count;
        clearCities.disabled = count === 0;
    }

    function filterCities() {
        const words = normalizeCity(citySearch.value.trim()).split(/[\s-]+/).filter(Boolean);
        let found = false;
        for (const input of cityInputs) {
            const city = normalizeCity(input.value);
            const matches = words.every((word) => city.includes(word));
            input.closest('.city-option').hidden = !matches;
            found = found || matches;
        }
        cityEmpty.hidden = found;
        cityOptions.scrollTop = 0;
    }

    cityTrigger.addEventListener('click', () => {
        initialCitySelection = cityInputs.map((input) => input.checked);
        citySearch.value = '';
        filterCities();
        updateCityCount();
        cityDialog.showModal();
    });

    cityDialog.addEventListener('change', updateCityCount);
    citySearch.addEventListener('input', filterCities);
    cityDialog.querySelector('.city-close').addEventListener('click', () => cityDialog.close());

    clearCities.addEventListener('click', () => {
        cityInputs.forEach((input) => { input.checked = false; });
        updateCityCount();
        citySearch.focus();
    });

    confirmCity?.addEventListener('click', () => {
        const selected = cityInputs.find((input) => input.checked);
        document.querySelector('#city-selection').textContent = selected?.value || 'Выбрать город';
        initialCitySelection = cityInputs.map((input) => input.checked);
        cityDialog.close();
    });

    cityDialog.addEventListener('click', (event) => {
        if (event.target === cityDialog) cityDialog.close();
    });

    cityDialog.addEventListener('close', () => {
        cityInputs.forEach((input, index) => { input.checked = initialCitySelection[index]; });
    });
}
