const roleSelect = document.querySelector('#id_role');
const collegeFields = document.querySelector('#college-fields');

if (roleSelect && collegeFields) {
    const updateCollegeFields = () => {
        const isCollege = roleSelect.value === 'college';
        collegeFields.hidden = !isCollege;
        collegeFields.disabled = !isCollege;
    };
    roleSelect.addEventListener('change', updateCollegeFields);
    updateCollegeFields();
}

const password = document.querySelector('#id_password');
const passwordToggle = document.querySelector('#password-toggle');

if (password && passwordToggle) {
    const icon = passwordToggle.querySelector('.material-symbols-outlined');
    passwordToggle.hidden = false;
    passwordToggle.addEventListener('click', () => {
        const visible = password.type === 'password';
        password.type = visible ? 'text' : 'password';
        passwordToggle.setAttribute('aria-label', visible ? 'Скрыть пароль' : 'Показать пароль');
        icon.textContent = visible ? 'visibility_off' : 'visibility';
    });
}
