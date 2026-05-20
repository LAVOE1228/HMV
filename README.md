# Comandos

find . -name "*.pyc" -delete

find . -path "*/contingencias/*" -name "*.dfx" -type f -delete

find . -type d -name "curves_qv" -exec rm -r {} +

find . -type f \( -name '*.acc' -o -name '*.lz4' -o -name '*.dfx' \) -delete

find . -type f \( -name '*.con' -o -name '*.mon' -o -name '*.sub' -o -name '*.xlsx' -o -name '*.json' -o -name '*.lz4' \) -delete

find . -type f \( -name '*.con' -o -name '*.mon' -o -name '*.sub' -o -name '*.xlsx' -o -name '*.json' -o -name '*.lz4' -o -name '*.txt' \) -delete

find . -type f -name "*.mpk.lz4" ! -name "*_process.mpk.lz4" -delete

find . -type d -name "600" -exec rm -rf {} +

find . -type d -name '*INV*' -exec rm -r {} +


find . -type f -name "*.sav" | while read sav; do
    mpk="${sav%.sav}.mpk.lz4"
    if [[ -f "$mpk" ]]; then
        sav_time=$(stat -c %Y "$sav")
        mpk_time=$(stat -c %Y "$mpk")
        if (( sav_time > mpk_time )); then
            echo "$sav"
        fi
    fi
done


# Prompts

Tengo varios archivos de esta clase, y tengo la siguiente estrucutra de mi directorio:

./temp/ouput/2029/contingencias/Limit_Transfers.xlsx
/temp/ouput/2030/contingencias/Limit_Transfers.xlsx
/temp/ouput/2031/contingencias/Limit_Transfers.xlsx
......

El contenido del archivo xlsx es el siguiente: 
Tiene un resumen de cuál es el intercambio máximo que ha tenido una transferencia de energía entre países (columna Intercambio), en diferentes tipos de demanda (columna Demand). Los intercambios máximos se muestran para dos tipos de escenarios, el primero es sin la inclusión del proyecto y el segundo es con la inclusión de una nueva línea de transmisión.


Quiero hacer varias cosas:
1. Quiero concatenar todos los archivos en un solo archivo excel en donde el nombre de las hojas será el respectivo año. Osea que hay que buscar la forma de concatenar invierno y verano en una sola hoja (Cada excel tiene una hoja llamada Summary VER, Summary INV)
2. Quiero hacer gráficas de la tendencia que ha tenido los resultados a lo largo de los años. Dame ideas de cómo puedo hacer esto. La idea sería comparar cómo han sido las máximas transferencias (columna Intercambio Máximo) que se han obtenido sin el proyecto y con el proyecto tanto para todos los diferente tipos de escenarios (Intercambio, demanda, invierno y verano)
3. Me gustaría otra gráfica en la que muestre en qué casos hemos tenido un impacto significativo por parte del proyecto



Estoy escribiendo un informe eléctrico que consiste en determinar las máximas capacidades de transferencia entre países, y quiero que me ayudes a parafrasear el texto y a mejorar la redacción. Comportate como un ingeniero eléctrico y un experto en redacción. 



## Nodos QV

- Casos a analizar: Realizar el análisis de estabilidad de tensión por medio de curvas QV para los casos de importación, en demanda máxima. Solamente para los Casos “Con proyectos”.

- Nodos a monitorear: Los indicados a continuación:
ST Garita 230 kV         53200 GAR230A        
ST Caja 230 kV            53000 CAJ230A
ST Cañas 230 kV        50050 CAS230A
ST Liberia 230 kV        50000 LIB230A
ST Palmar 230 Kv       56100 PAL230A
 
- Contingencias: Las contingencias a considerar serán: Pérdidas de generación mayores a 60 MW en el sistema de Costa Rica y líneas de transmisión de 230 kV del sistema de Costa Rica.


## Prompt curvas QV

Tengo varios archivos curves_qv, en los siguientes directorios:

./temp/ouput/2029/contingencias/Limit_Transfers.xlsx
/temp/ouput/2030/contingencias/Limit_Transfers.xlsx
/temp/ouput/2031/contingencias/Limit_Transfers.xlsx
...... (El número de años puede variar)

Quiero crear un script que tenga una función que me haga lo siguiente:

1. Creame una carpeta en el siguiente directorio "./temp/output/report/06_curvas_qv", en donde se guardaron todos los resultados, la función recibirá como argumentos esta dirección y la dirección padre donde se encuentran las carpetas con los archivos excel ("./temp/output")

2. Quiero que me crees una carpeta con el año y que copies el archivo excel, con un formato especifico, al final de este prompt te voy a pasar un ejm de un código que utiliza el formato que deseso (copias los colores, los estilos, etc).

3.  El archivo excel tiene las siguientes columnas:
From Country	To Country	Demand	Season	Year	Potencia [MW]	Contingencia	Bus	Nombre	0.8	0.81	0.82	0.83	0.84	0.85	0.86	0.87	0.88	0.89	0.9	0.91	0.92	0.93	0.94	0.95	0.96	0.97	0.98	0.99	1	1.01	1.02	1.03
Quiero que me hagas las siguientes gráficas:
Creame una gráfica por combinación de paises que haya ("From Country", "To Country") y me vas a crear dos subplots, uno para verano y otro para invierno (columna "Season") y dentro de cada subplot vas a crear una gráfica por el número de buses que haya, columna "Bus", y dentro de cada gráfica de barra vas a gráficar cada uno de las contingencias registradas (columna "Contingencia") y vas a plotear los respectivos valores, desde 0.8 a 1.1.

Te voy a suministrar un ejemplo de mi archivo curves_qv.xlsx

Las imágenes debes guardarlas en un subdirectorio del año, la carpeta se debe llamar gráficas_curvas.



Descripción del Algoritmo de find_max_power_by_bus
Objetivo General
El algoritmo determina la máxima capacidad de inyección de potencia que puede soportar cada subestación (bus) en Panamá sin provocar nuevas sobrecargas en el sistema eléctrico, considerando análisis de contingencias N-1. Para mantener el balance generación-demanda, el algoritmo reduce sistemáticamente la generación convencional en Panamá siguiendo un orden de mérito (merit order), y cuando ya no hay más capacidad disponible de generación convencional, permite la exportación de energía hacia Costa Rica a través del enlace de interconexión.

Proceso Iterativo Principal
El algoritmo opera mediante un proceso iterativo incremental que se ejecuta para cada combinación de base de datos (escenarios de demanda: seco/lluvioso) y bus de interés. En cada iteración, se realiza lo siguiente:

Preparación Inicial: Se carga la base de datos limpia en PSS/E, se crea un generador ficticio en el bus de análisis con potencia inicial de 0 MW, y se cambia el nodo slack del sistema del bus 6264 al bus 14319 para tener control sobre el balance de potencia. Además, se registran las sobrecargas del caso base como referencia.

Reducción de Generación Convencional: En cada iteración, el algoritmo toma el siguiente generador disponible según el orden de mérito correspondiente a la temporada (seco o lluvioso). Este orden de mérito establece la secuencia en que los generadores convencionales de Panamá deben reducir su generación. El algoritmo verifica que el generador esté en servicio, captura su potencia actual, la reduce a cero MW, y calcula cuánta potencia se liberó considerando también la compensación automática del slack.

Inyección de Potencia en el Bus de Interés: La potencia liberada por el generador convencional se inyecta en el bus de análisis, incrementando acumulativamente la potencia del generador ficticio. Este proceso simula la entrada de nueva generación (típicamente renovable no convencional) en esa subestación específica.

Análisis de Contingencias N-1: Con la nueva configuración, se ejecuta un análisis exhaustivo de contingencias N-1 (salida de cada elemento individualmente) sobre los elementos del subsistema de interés. Este análisis identifica todas las líneas y transformadores que quedan sobrecargados después de cada contingencia.

Detección de Nuevas Sobrecargas: El algoritmo compara las sobrecargas detectadas con las del caso base mediante un anti-join sobre las claves (bus_from, bus_to, line_id). Si aparece alguna sobrecarga nueva que no existía en el caso base, el proceso se detiene y se registra la potencia máxima alcanzada (la iteración anterior). Si no hay nuevas sobrecargas, continúa iterando.

Exportación a Costa Rica: Una vez agotado el orden de mérito (no quedan más generadores convencionales disponibles en Panamá), el algoritmo permite incrementos de potencia adicionales de 50 MW, lo que representa la exportación de energía hacia Costa Rica a través de la interconexión. Esto asegura el balance energético cuando la capacidad de reducción local se ha agotado completamente.

Criterio de Parada y Resultados
El algoritmo finaliza cuando aparece una nueva sobrecarga que compromete la seguridad operativa del sistema. Los resultados se almacenan en archivos Excel que incluyen: el bus analizado, la potencia máxima de inyección alcanzada, el elemento sobrecargado, la contingencia que provocó la sobrecarga, el cargabilidad, y metadatos de la base de datos. Este proceso se repite para cada bus de interés en todos los escenarios temporales (seco/lluvioso) y de demanda configurados.



Entiende muy bien el excel de salida de path_results, para ello ejecuta el script e imprime en terminal, quiero utilizar plotly para hacer lo siguiente:

1. Crea toda la lógica en ploty_curves_qv
2. Vas a crear un archivo html por cada valor único de las siguientes columnas:
Año	Demanda	Temporada
3. Dentro de cada html vas a crear una grilla de dimension 3 * int(N/3), donde N son los valores únicos de la columna Bus.
4. El excel tiene data para realizar curvas QV, donde el nombre de la columna será el respectivo valor de tensión y su valor respectivo será el valor de Q. Existe diferente data para una misma barra que corresponde al nombre de la contingencia. Quiero que en una sola gráfica se grafiquen todas los trazos para una misma barra, no es necesario mostrar la leyenda. El nombre de la subgrafica será el respectivo valor que tengas en la ssiguientes columnas:
Bus,	Nombre,    Zona
5. Quiero que hagas todo esto lo más simple posible, no hagas nada que no te haya pedido


Eres un experto en ingeniería eléctrica y redacción técnica. Estoy escribiendo un informe sobre la máxima incorporación de energías renovables en el sistema eléctrico de Panamá. Quiero que me apoyes en varias tareas, para ello al inicio de cada parrafo te diré la tarea que quiero y en algunos casos de forma simple, cómo por ejemplo:
Redacción: Te daré un parrafo....
Análisis Técnico: Necesito que me des un análisis de la siguiente tabla....