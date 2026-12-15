// static/js/dashboard.js
// Gráficas del dashboard SIAQ (admin / usuario)

document.addEventListener("DOMContentLoaded", function () {
  // Los datos vienen del HTML (Flask los imprime como JSON)
    const datosCategoria = window.SIAQ_CHARTS?.categoria || {};
    const datosTendencia = window.SIAQ_CHARTS?.tendencia || {};
    const datosArea = window.SIAQ_CHARTS?.area || {};
    const datosSeveridad = window.SIAQ_CHARTS?.severidad || {};

    const opcionesGrafica = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { display: false },
            tooltip: {
            backgroundColor: "#fff",
            titleColor: "#111",
            bodyColor: "#444",
            borderColor: "#eee",
            borderWidth: 1,
        },
    },
    scales: {
        x: {
            ticks: { color: "#6b7280", font: { size: 11 } },
            grid: { color: "#f0f0f0" },
        },
        y: {
            ticks: { color: "#6b7280", font: { size: 11 } },
            grid: { color: "#f0f0f0" },
            beginAtZero: true,
        },
    },
};

  // --- Categoría (barras) ---
    const elCat = document.getElementById("chart-categoria");
    if (elCat) {
    new Chart(elCat, {
        type: "bar",
        data: {
                labels: Object.keys(datosCategoria).length
                ? Object.keys(datosCategoria)
                : ["Sin datos"],
            datasets: [
                {
                    label: "Quejas",
                    data: Object.keys(datosCategoria).length
                    ? Object.values(datosCategoria)
                    : [0],
                    backgroundColor: "#bb0a30",
                    borderRadius: 4,
                },
            ],
        },
        options: opcionesGrafica,
    });
}

  // --- Tendencia (línea) ---
    const elTen = document.getElementById("chart-tendencia");
    if (elTen) {
        const meses = Object.keys(datosTendencia).sort();
        const nombresMes = [
            "Ene", "Feb", "Mar", "Abr", "May", "Jun",
            "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
        ];

    new Chart(elTen, {
        type: "line",
        data: {
            labels: meses.length
                ? meses.map((m) => {
                const p = m.split("-");
                return nombresMes[+p[1] - 1] + " " + p[0].slice(2);
            })
            : ["Sin datos"],
        datasets: [
            {
                label: "Quejas",
                data: meses.length ? meses.map((m) => datosTendencia[m]) : [0],
                borderColor: "#bb0a30",
                backgroundColor: "rgba(187,10,48,0.15)",
                fill: true,
                tension: 0.3,
            },
        ],
    },
    options: opcionesGrafica,
    });
}

  // --- Área (dona) ---
    const elArea = document.getElementById("chart-area");
    if (elArea) {
        new Chart(elArea, {
            type: "doughnut",
            data: {
                labels: Object.keys(datosArea).length
                ? Object.keys(datosArea)
                : ["Sin datos"],
        datasets: [
            {
                data: Object.keys(datosArea).length
                    ? Object.values(datosArea)
                    : [1],
                backgroundColor: [
                    "#bb0a30",
                    "#17a2b8",
                    "#6f42c1",
                    "#fd7e14",
                    "#20c997",
                    "#e83e8c",
                ],
            },
        ],
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                position: "right",
                labels: { color: "#6b7280", boxWidth: 12 },
                },
            },
        },  
    });
}

  // --- Severidad (dona) ---
    const elSev = document.getElementById("chart-severidad");
    if (elSev) {
        new Chart(elSev, {
        type: "doughnut",
        data: {
            labels: Object.keys(datosSeveridad).length
            ? Object.keys(datosSeveridad)
            : ["Sin datos"],
            datasets: [
            {
                data: Object.keys(datosSeveridad).length
                ? Object.values(datosSeveridad)
                : [1],
                backgroundColor: ["#dc3545", "#ffc107", "#28a745"],
            },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
            legend: {
                position: "right",
                labels: { color: "#6b7280", boxWidth: 12 },
            },
            },
        },
        });
    }
});
