export const validator = () => {
    const string = (value, min = 1, max = Infinity) =>{
        if (typeof value === 'string') {
            value = value.trim();
            const length = value.length;
            return length >= min && length <= max;
        }
        return false;
    }

    const isEmail = (value) => {
        const regexEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;  //esta variable esta asignada para que solo acepte los caracteres de un email
        return regexEmail.test(value);
    }

    const isPassword = (value) => {
        const regexPass = /^(?=.*[a-z])(?=.*[A-Z])(?=.*[!@#$%^&*])[A-Za-z\d!@#$%^&*]{8,}$/; //este parametro es asignada para la contraseña, para ver si contien de manera correcta MAYUSCULAS y minusculas, asi cmo caracteres
        return regexPass.test(value);
    }

    const match = (value1, value2) => {
        if (typeof value1 === 'string' && typeof value2 === 'string') {
            return value1.trim() === value2.trim ()
        }
        return false 
    }


    return{
        string,
        isEmail,
        isPassword,
        match
    }
}