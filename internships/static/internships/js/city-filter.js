const cityDialog = document.querySelector('#city-dialog');
const cityTrigger = document.querySelector('.city-trigger');
const cityCheckboxes = Array.from(cityDialog.querySelectorAll('input[name="city"]'));
const cityCount = cityDialog.querySelector('.city-count');
const clearCities = cityDialog.querySelector('.city-clear');
const cityOptions = cityDialog.querySelector('.city-options');
const citySearch = cityDialog.querySelector('#city-search');
const cityEmpty = cityDialog.querySelector('.city-empty');
let initialCitySelection = [];

function updateCityCount() {
    const count = cityCheckboxes.filter((checkbox) => checkbox.checked).length;
    cityCount.textContent = 'Выбрано ' + count;
    clearCities.disabled = count === 0;
}

function filterCities() {
    const words = citySearch.value.trim().toLocaleLowerCase('ru').split(/[\s-]+/);
    let found = false;
    for (const checkbox of cityCheckboxes) {
        const city = checkbox.value.toLocaleLowerCase('ru');
        const matches = words.every((word) => city.includes(word));
        checkbox.closest('.city-option').hidden = !matches;
        found = found || matches;
    }
    cityEmpty.hidden = found;
    cityOptions.scrollTop = 0;
}

cityTrigger.addEventListener('click', () => {
    initialCitySelection = cityCheckboxes.map((checkbox) => checkbox.checked);
    citySearch.value = '';
    filterCities();
    updateCityCount();
    cityDialog.showModal();
});

cityDialog.addEventListener('change', updateCityCount);
citySearch.addEventListener('input', filterCities);
cityDialog.querySelector('.city-close').addEventListener('click', () => cityDialog.close());

clearCities.addEventListener('click', () => {
    cityCheckboxes.forEach((checkbox) => { checkbox.checked = false; });
    updateCityCount();
    citySearch.focus();
});

cityDialog.addEventListener('click', (event) => {
    if (event.target === cityDialog) cityDialog.close();
});

cityDialog.addEventListener('close', () => {
    cityCheckboxes.forEach((checkbox, index) => { checkbox.checked = initialCitySelection[index]; });
});
