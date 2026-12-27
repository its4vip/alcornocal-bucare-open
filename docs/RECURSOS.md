# Recursos necesarios y recomendaciones

## Lo mínimo para empezar (coste cero)

| Recurso | Para qué | Nota |
|---|---|---|
| Python 3.11+ | `tools/` (solo biblioteca estándar) | sin `pip install` para el núcleo |
| Git + cuenta en GitHub (o GitLab) | versionado; repositorio privado mientras haya datos de vivos | plantilla → *Use this template* para no heredar nada |
| Editor de texto / VS Code | editar GEDCOM y JSON | |
| Un cuaderno o grabadora de voz | entrevistas a la familia | graba con permiso, anota fecha y quién habla |
| Teléfono o escáner | fotografiar documentos | luz natural, plano, sin sombras, resolución completa |

## Lo que ahorra tiempo (opcional)

- `pdftotext` (poppler) y `PyMuPDF` (`python -m pip install pymupdf`): texto de PDF e
  imágenes de sus páginas para transcribir.
- OCR (Tesseract, OCR de Windows): solo para escaneos **impresos**; el manuscrito se lee a
  ojo y se marca «requiere lectura humana».
- `git worktree`: varias sesiones a la vez sin mezclar cambios.
- Un visor local de transcripciones (HTML autónomo con imagen y texto al lado). En esta
  plantilla no viene incluido; ver «Fases siguientes» en `01-PLAN-DESARROLLO.md`.

## De dónde salen los registros

Orden recomendado, por coste y por tasa de acierto:

1. **Archivo familiar**: cajas, álbumes, carpetas de Dropbox/Drive, documentos que guarda
   un pariente mayor. Suele incluir un índice (hoja de cálculo) con archivo/libro/folio de
   cada documento. Es lo primero que hay que preguntar.
2. **Entrevistas**: los mayores saben fechas de defunción, direcciones, apodos, oficios y
   quién emigró. Graba, transcribe y guarda la cita.
3. **Registro civil** del país correspondiente (partidas de nacimiento, matrimonio,
   defunción). Muchos tienen portal en línea; otros exigen carta o trámite presencial.
4. **Archivos parroquiales** (bautismo, matrimonio, sepelio) hasta la creación del registro
   civil. Muchos están microfilmados o digitalizados.
5. **Portales de genealogía con registros digitalizados** (FamilySearch, MyHeritage,
   Ancestry, Geneanet): úsalos **en modo lectura** para localizar imágenes y colecciones;
   sus árboles públicos son pistas, no pruebas.
6. **Archivos nacionales/provinciales, protocolos notariales, expedientes militares y de
   migración, prensa histórica**.
7. **Libros y compilaciones genealógicas locales**: útiles para pistas; `PROBABLE` como
   máximo.

Directorios genéricos de fondos por país: guías de los archivos nacionales, *FamilySearch
Research Wiki*, *Cyndi's List*, *WorldGenWeb*, *OnGenealogy*. Son guías de dónde mirar: se
cita el registro, nunca el directorio.

## Archivos digitales europeos (directorio)

Directorio de 95 webs gratuitas de 29 países europeos publicado por *The Ancestor Hunt*
(Kenneth R. Marks, diciembre de 2026), «95 European Digital Archives for Free Genealogy
Records»: <https://theancestorhunt.com/blog/95-european-digital-archives-for-free-genealogy-records/>
(la tabla completa está en un PDF enlazado desde el artículo). Son portales nacionales o
agregadores —**dónde buscar el registro**, no la prueba: se cita el registro, no el portal—.
Selección de los países que más se usan desde este método (enlaces comprobados al añadirlos):

| País / zona | Portal | Qué hay |
|---|---|---|
| Pan-europeo | Europeana — europeana.eu | objetos digitales de bibliotecas y archivos |
| Pan-europeo | Archives Portal Europe — archivesportaleurope.net | descripciones de fondos y enlaces a digitalizaciones |
| Pan-europeo | Matricula Online — data.matricula-online.eu | registros parroquiales de varias diócesis |
| Pan-europeo | Arolsen Archives — arolsen-archives.org | persecución nazi, trabajos forzados, desplazados |
| España | PARES, Portal de Archivos Españoles — pares.mcu.es | archivos estatales, militares, Órdenes Militares, expedientes |
| España | Biblioteca Virtual de Prensa Histórica — prensahistorica.mcu.es | prensa histórica digitalizada |
| España | Biblioteca Digital Hispánica — bdh.bne.es | libros, mapas, manuscritos, fotografías |
| Francia | FranceArchives — francearchives.gouv.fr | portal nacional y enlaces a los archivos departamentales |
| Francia | Gallica — gallica.bnf.fr | prensa, libros, directorios, mapas |
| Francia | Mémoire des Hommes (Ministerio de Defensa) | expedientes militares y bajas de guerra |
| Francia | Archives Nationales d'Outre-Mer | registros civiles de colonias y territorios de ultramar |
| Italia | Antenati, Archivio di Stato — antenati.cultura.gov.it | registros civiles (nacimiento, matrimonio, defunción) |
| Italia | Internet Culturale — internetculturale.it | libros, manuscritos, mapas, colecciones de bibliotecas |
| Portugal | Digitarq — digitarq.arquivos.pt | registros parroquiales, pasaportes, notariales |
| Portugal | Tombo.pt — tombo.pt | índice de registros parroquiales digitalizados |
| Portugal | Biblioteca Nacional Digital — bndigital.bnportugal.gov.pt | libros, mapas, prensa |

Notas para usarlo sin equivocarse:

- **No cubre Latinoamérica**: para Venezuela y Colombia siguen mandando FamilySearch, los
  archivos diocesanos y los registros civiles locales (ver arriba).
- **Faltan los archivos departamentales franceses** (p. ej. Corse-du-Sud y Haute-Corse):
  para registros parroquiales de Córcega hay que ir al archivo departamental, no al portal
  nacional.
- Muchos de estos portales bloquean al navegador automático (403): se consultan a mano y se
  anota en la bitácora.
- La tabla del PDF **no trae URLs**: los enlaces de arriba son los portales oficiales.

## Cómo se usan los documentos

- **Transcribe lo que ves** en `data/transcripciones/S<n>.md`, una página = un bloque, con
  el método (capa de texto / OCR / lectura humana) y la calidad.
- **Manuscritos difíciles**: dos lecturas independientes; si no coinciden, marca `[?]` y
  pide revisión humana. Lo dudoso se marca, no se rellena.
- **Páginas contiguas**: al encontrar un registro, mira el reverso y las páginas vecinas
  (hermanos, matrimonios, entierros del mismo año).
- **Variantes de nombre**: prueba grafía local, grafía antigua, con y sin tildes, apellidos
  invertidos. Dos grafías = dos búsquedas.
- **Derechos**: un documento con copyright de terceros no entra en el repositorio; se cita
  su referencia y se guarda, si acaso, en `acopio/` (no versionado).
- **Privacidad**: los vivos no salen en la versión pública. Al compartir, usa una
  exportación redactada, nunca la carpeta de trabajo ni capturas del visor.

## Notas de campo

- **Identificadores**: cuando la imagen venga de un portal o base de datos, anota en
  `archivo` el identificador completo (colección, `film/item`, *ark*, libro/folio/acta). Sin
  él, el hallazgo no se puede volver a abrir y no sirve como cita.
- **Portales que bloquean**: si un portal rechaza el navegador automático (403, Cloudflare),
  consúltalo a mano en tu navegador; el bloqueo no significa que el registro no exista.
  Anota en la bitácora que se consultó a mano.
- **Cuándo empieza el registro civil**: cada país tiene su fecha. Antes de ella solo hay
  tablas decenales o índices (nombre y fecha, sin imagen del acta) y registros parroquiales;
  busca primero el índice, luego el libro.
- **Homónimos**: antes de dar por buena una coincidencia de nombre, compara padres, cónyuge,
  oficio y lugar (ver `docs/REGLAS-EVIDENCIA.md`, «Homónimos y conflaciones»).

## Presupuesto de tiempo realista

- Preparación y primera entrevista: una tarde.
- Primeros vínculos `PROVEN`: una sesión de 2–4 h por vínculo, según el país y la
  disponibilidad en línea del registro.
- El cuello de botella casi siempre es **abrir la imagen** del registro, no encontrarla.
