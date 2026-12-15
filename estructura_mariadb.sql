-- SIAQ: estructura inicial para MariaDB 10.11. Ejecutar solo en una base vacia.
-- No contiene datos ni elimina tablas.
CREATE DATABASE IF NOT EXISTS `siaq` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `siaq`;

CREATE TABLE `usuarios_siaq` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `nombre` VARCHAR(100) NOT NULL,
  `email` VARCHAR(120) NOT NULL,
  `password` VARCHAR(255) NOT NULL,
  `rol` VARCHAR(20) NULL,
  `foto` VARCHAR(200) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_usuarios_siaq_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=1003;

CREATE TABLE `usuario` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `nombre` VARCHAR(100) NOT NULL,
  `email` VARCHAR(120) NOT NULL,
  `password` VARCHAR(255) NOT NULL,
  `rol` VARCHAR(20) NULL,
  `foto` VARCHAR(200) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_usuario_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=1002;

CREATE TABLE `usuarios` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `nombre` VARCHAR(50) NOT NULL,
  `email` VARCHAR(120) NOT NULL,
  `password` VARCHAR(200) NOT NULL,
  `rol` VARCHAR(20) NOT NULL DEFAULT 'usuario',
  `foto` VARCHAR(255) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_usuarios_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=9;

CREATE TABLE `quejas` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `folio` VARCHAR(30) NULL,
  `fecha_registro` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `fecha` DATE NULL,
  `orden` VARCHAR(40) NULL,
  `cliente` VARCHAR(150) NULL,
  `telefono` VARCHAR(40) NULL,
  `correo` VARCHAR(150) NULL,
  `modelo` VARCHAR(80) NULL,
  `placas` VARCHAR(30) NULL,
  `asesor` VARCHAR(120) NULL,
  `descripcion` LONGTEXT NULL,
  `categoria` VARCHAR(80) NULL,
  `area` VARCHAR(80) NULL,
  `severidad` VARCHAR(30) NULL,
  `estado` VARCHAR(30) NULL,
  `hash_duplicado` VARCHAR(64) NOT NULL,
  `comentario_resolucion` LONGTEXT NULL,
  `fecha_resolucion` DATETIME(3) NULL,
  `responsable_resolucion` VARCHAR(100) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_quejas_hash_duplicado` (`hash_duplicado`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=1002;

CREATE TABLE `respaldos_siaq` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `archivo` VARCHAR(255) NOT NULL,
  `fecha` DATETIME(3) NOT NULL,
  `tamanio` BIGINT NULL,
  `responsable` VARCHAR(150) NOT NULL,
  `estado` VARCHAR(30) NULL,
  `tipo` VARCHAR(30) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_respaldos_siaq_archivo` (`archivo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=2;

CREATE TABLE `historial_seguridad` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `fecha` DATETIME(3) NOT NULL,
  `responsable_id` INT NULL,
  `responsable` VARCHAR(100) NOT NULL,
  `usuario_afectado_id` INT NULL,
  `usuario_afectado` VARCHAR(100) NULL,
  `accion` VARCHAR(100) NOT NULL,
  `descripcion` LONGTEXT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=1;

CREATE TABLE `permisos_usuario` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `usuario_id` INT NOT NULL,
  `dashboard` TINYINT(1) NOT NULL,
  `quejas` TINYINT(1) NOT NULL,
  `analisis` TINYINT(1) NOT NULL,
  `calidad` TINYINT(1) NOT NULL,
  `importar` TINYINT(1) NOT NULL,
  `reportes` TINYINT(1) NOT NULL,
  `perfil` TINYINT(1) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_permisos_usuario_usuario_id` (`usuario_id`),
  CONSTRAINT `fk_permisos_usuario` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios_siaq` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci AUTO_INCREMENT=2;
