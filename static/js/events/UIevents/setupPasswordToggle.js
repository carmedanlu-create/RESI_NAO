import { getPasswordIcons } from '../../selectors.js';

export const setupPasswordToggle = () => {
    const icons = getPasswordIcons();   // ← Aquí sí se ejecuta el querySelectorAll

    icons.forEach(element => {
        element.addEventListener('click', () => {
            const field = element.closest('.form__campo--password');
            const input = field.querySelector('.form__input');
            const icon  = field.querySelector('.form__icon');  // ← con el punto

            if (!input || !icon) return;

            if (input.type === 'password') {
                input.type = 'text';
                icon.classList.remove('fa-eye');
                icon.classList.add('fa-eye-slash');
            } else {
                input.type = 'password';
                icon.classList.remove('fa-eye-slash');
                icon.classList.add('fa-eye');
            }
        });
    });
};