import { validator } from "../../utils/validator.js";
import { showAlert } from "../../utils/showAlert.js";

export const setupFormRegistro = () => {
  const form = document.querySelector("#formRegistro");
  const { string, isEmail, isPassword, match } = validator();

  if (!form) return;

  form.addEventListener("submit", (e) => {
    e.preventDefault();

    const name = document.querySelector("#name").value.trim();
    const email = document.querySelector("#email").value.trim();
    const password = document.querySelector("#password").value;
    const repeat_password = document.querySelector("#repeat_password").value;

    if (!string(name, 3, 50)) {
    showAlert(
        "El nombre es obligatorio y debe tener entre 3 a 50 caracteres",
        "error"
    );
    return;
    }

    if (!isEmail(email)) {
    showAlert("Este no es un email.", "error");
    return;
    }

    if (!isPassword(password)) {
    showAlert(
        "La contraseña debe tener mínimo 8 caracteres, incluir al menos una letra mayúscula, una minúscula y un carácter especial (! @ # $ % ^ & *)",
        "error"
    );
    return;
    }

    if (!match(password, repeat_password)) {
    showAlert("Las contraseñas no son iguales", "error");
    return;
    }

    // Validaciones OK → enviar a Flask (/registrar)
    form.submit();
});
};
