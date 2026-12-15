export const showAlert = (message, type) => {
    const alertExists = document.querySelector('.alert');
    if (alertExists) alertExists.remove();

    const div = document.createElement('div')
    div.classList.add('alert', type);

    const textAlert = document.createElement('p');
    textAlert.classList.add('text-alert');
    textAlert.textContent = message;

    const iconError = document.createElement('i');
    iconError.classList.add('fa-solid', 'fa-triangle-exclamation');

    const iconSuccess = document.createElement('i');
    iconSuccess.classList.add('fa-solid', 'fa-circle-check');

    if (type === 'error') {
        div.appendChild(iconError);
        div.appendChild(textAlert);
    } else if (type === 'success') {
        div.appendChild(iconSuccess);
        div.appendChild(textAlert);
    }

    const form = document.querySelector('.form');
    const content = document.querySelector('.login__contenido');

    content.insertBefore(div, form);

    setTimeout ( () => div.remove(), 5000);
}