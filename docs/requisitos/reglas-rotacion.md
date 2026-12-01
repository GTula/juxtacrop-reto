# Reglas de rotación: justificación (tarjeta 4.3)

Qué secuencias de cultivos son desfavorables o favorables, por qué, y con qué fuente.
Es la base para las reglas de `backend/app/domain/rotacion` y sus umbrales en `backend/config/reglas/`.

> **Estado de verificación.** Investigación de diciembre 2026. Se leyeron completos 9 documentos
> (5 de INIA, el informe ANII de Ernst et al., INTA Pergamino, Embrapa): lo que sale de ellos está
> marcado ✅. Lo marcado ⚪ sale de resúmenes de búsqueda y fuentes extranjeras secundarias.
> Columna "Verif.": ⚪ resumen de búsqueda · ✅ verificado en el documento.
>
> Los umbrales (años, cantidad de repeticiones) son orientativos y deben revisarse con un ingeniero
> agrónomo (tarjeta 6.5).

## 1. Principio general

Rotar sirve porque muchas plagas, enfermedades y malezas se especializan en un cultivo huésped y
sobreviven en el **rastrojo** o en el suelo. Si el cultivo siguiente es otro huésped del mismo patógeno,
el ciclo continúa; si no lo es, el inóculo baja. Por eso la regla útil no es "misma familia botánica"
sino **"comparte enfermedades con el cultivo anterior"**: hay cultivos de distinta familia que comparten
patógenos (soja y girasol: esclerotinia) y cultivos de la misma familia donde el orden importa
(rastrojo de maíz → trigo: fusariosis).

## 2. Secuencias desfavorables

| # | Secuencia | Por qué | Intervalo sugerido | Fuente | Verif. |
|---|---|---|---|---|---|
| D1 | **Trigo o cebada sobre rastrojo de trigo, cebada o maíz** | INIA: "Evitar la siembra de trigo sobre rastrojos infectados de trigo, cebada o maíz". Son el principal reservorio de *Fusarium graminearum*; en años normales la fusariosis es "significativamente mayor" sobre esos rastrojos. El de soja también puede mantener el hongo. La rotación es "medianamente eficaz" y en años muy favorables a la enfermedad el antecesor pesa poco. La mancha amarilla también sobrevive en el rastrojo | 1 temporada de invierno con no hospedante | Guía de fusariosis, INIA La Estanzuela 2014 [1] (✅); Aapresid [2] (⚪) | ✅ |
| D2 | **Raigrás como antecesor o "puente" de trigo/cebada** | El raigrás guacho es hospedante de mancha amarilla; se recomienda eliminarlo | — | Aapresid [2] | ⚪ |
| D3 | **Soja, girasol, colza y arveja cerca entre sí** | Comparten esclerotinia (*Sclerotinia sclerotiorum*). Los esclerocios sobreviven 6–8 años en el suelo | 3 a 5 años entre hospedantes (según la fuente) | INTA Pergamino [7] (✅: "evitar la inclusión de hospedantes susceptibles en la rotación (soja, colza, arveja, lenteja…)", sin años); ITACyl [3], Syngenta [4], Agrositio [5], Agrometea [6] (⚪, intervalos y supervivencia) | ✅ hospedantes · ⚪ años |
| D4 | **Colza sobre colza** | Pie negro (*Phoma lingam*) sobrevive en el rastrojo. INIA recomienda "no sembrar canola sobre canola" y "sembrar a >500 metros de distancia de rastrojo contaminado". La presentación no da un intervalo en años (el "1, 2 o 3 años" que circulaba en búsquedas no figura en el PDF) | No repetir colza; intervalo en años a definir con experto (provisorio: 3) | INIA, Stewart, García, Kaspary y Mazzilli [8] | ✅ |
| D5 | **Arveja sobre arveja (o leguminosas muy frecuentes)** | *Ascochyta* en restos de arveja; *Aphanomyces* persiste 10+ años y depende de la frecuencia de leguminosas | ≥ 3 años entre arvejas; ideal 1 arveja cada 6 años | MAPA España 1996 [9]; The Western Producer [10] | ⚪ |
| D6 | **Soja sobre soja / alta frecuencia de soja** | **Uruguay:** seguir con agricultura de alta frecuencia de soja más de 5–7 años implicó perder **320 kg de soja/ha/año** (~1400 kg/ha menos a los 10 años). Lo que pesa no son los años de agricultura sino la frecuencia de soja, y "soja como cultivo antecesor" también fue significativo. Además multiplica nematodos (rotar con no hospedantes bajó ~70 % los quistes en un año, Brasil) | Evitar 2 sojas seguidas; limitar la frecuencia de soja | Ernst et al., proyecto ANII FSA_1_2018 [13] (✅); Embrapa [11], Cultivar [12] (⚪) | ✅ Uruguay · ⚪ nematodos |
| D7 | **Maíz sobre maíz** | El tizón (*Exserohilum turcicum*) y otros patógenos necrotróficos sobreviven en el rastrojo; el monocultivo es factor de riesgo | Rotar con soja o trigo | UNLP [14]; Rev. Fac. Agronomía UBA [15] | ⚪ |
| D8 | **Arroz sobre arroz** | Experimento de largo plazo de INIA Treinta y Tres (3 zafras): arroz continuo rindió 9360 kg/ha vs 10.313–10.457 en rotaciones; fue el arroz más caro (1837 USD/ha) y **el único con margen bruto negativo (−22 USD/ha)**. El mejor margen (418 USD/ha) fue el arroz después de soja. Además, "el aumento de la frecuencia de arroz en la rotación es el causante de mayor emisión de GEI", y el arroz continuo tuvo menor eficiencia de uso de N | Alternar con soja o pasturas | INIA, Serie Técnica 257 [16]; Revista INIA 74 [17] | ✅ |
| D9 | **Agricultura continua sin pasturas ni coberturas** | Experimento de La Estanzuela (1963–2015, simulado con el modelo Century): rotación con pasturas **+0,13 t C/ha/año**; rotaciones sin pasturas **−0,30** (fertilizada) y **−0,52** (sin fertilizar). Sin pasturas, la erosión fue el 21–34 % de las pérdidas de C, contra 13 % con pasturas. Una rotación con cultivos de cobertura mantuvo el C del suelo | Incluir pasturas o cultivos de cobertura | Baethgen y Rubio, Revista INIA 65 [18] (✅); Revista INIA 59 [19], MGAP [20] (⚪) | ✅ |

## 3. Secuencias favorables

| # | Secuencia | Por qué | Fuente | Verif. |
|---|---|---|---|---|
| F1 | **Leguminosa (soja) antes de maíz** | Más nitratos en el suelo durante el ciclo. Maíz: 7414 kg/ha tras soja vs 6438 kg/ha tras maíz (Argentina). El efecto depende de la región: un estudio de Illinois encontró lo contrario | UBA, González et al. 2015 [21]; Univ. Illinois [22] | ⚪ |
| F2 | **Vicia como cobertura antes de un cereal** | Aporte de N de **70–140 kg/ha** (C/N 10–23), contra 25–80 kg/ha de la avena (C/N 40–50) y 120–130 de la mezcla vicia + gramínea. El beneficio en rendimiento varía con el año (ensayos argentinos) | Proyecto FPTA de cultivos de servicio (Ausid, EEMAC), Revista INIA 74 [23] (✅); Revista INIA 60 [24] (⚪) | ✅ |
| F3 | **Colza (o una leguminosa) antes de trigo** | Ensayo de 6 años en Passo Fundo (Brasil): trigo tras tremoço o colza rindió 2826 kg/ha vs 2430 kg/ha tras avena o lino (diferencia significativa). Ojo: compara secuencias (tremoço+colza vs avena+lino), no aísla a la colza. La colza no hospeda las enfermedades del trigo | Dos Santos et al., Embrapa [25] (✅); Aapresid [2] (⚪) | ✅ |
| F4 | **Rotación con pasturas (alfalfa, trébol)** | Las pasturas duplicaron las entradas de C al suelo (4,84 vs 1,93–2,39 t C/ha/año) y redujeron la erosión. En arroz, las rotaciones con pasturas tuvieron el margen más estable (coef. de variación 40 % vs 282 %) | Revista INIA 65 [18]; Serie Técnica 257 [16] | ✅ |

## 4. Mitos descartados

- **Sorgo antes de soja (alelopatía).** El efecto se limita a la emergencia si la soja se siembra hasta
  ~40 días después del sorgo; el rendimiento final no se afecta. **No se modela como desfavorable.**
  Fuente: UFV/Embrapa [26].
- **"Misma familia = mala rotación".** Demasiado grosera (ver sección 1). Se reemplaza por grupos de
  enfermedades compartidas.

## 5. Cómo se traduce a reglas

Implementado en `backend/app/domain/rotacion/rules.py`. Los grupos de cultivos, los umbrales y las
fuentes de cada regla están en `backend/config/reglas/rotacion.json`, para que el experto pueda
ajustarlos sin tocar código. Las reglas usan grupos de enfermedades compartidas en lugar de la familia:

| Grupo | Cultivos | Regla | Gravedad |
|---|---|---|---|
| `cereal-rastrojo` (fusariosis, mancha amarilla) | trigo, cebada, raigrás; maíz como **fuente** | Trigo/cebada después de un cultivo del grupo (D1, D2) | aviso; alerta si 2+ seguidas |
| `esclerotinia` | soja, girasol, colza, arveja | Dos hospedantes a menos de N años (D3, N configurable: 3) | aviso |
| `phoma` | colza | Colza a menos de N años de colza (D4, N provisorio: 3) | alerta |
| `ascochyta` | arveja | Arveja a menos de 3 años de arveja (D5) | alerta |
| — | mismo cultivo | Monocultivo: soja-soja, maíz-maíz, arroz-arroz (D6–D8) | aviso; alerta si 3+ |
| — | sin pasturas ni coberturas | Ninguna pastura/cobertura en las temporadas cargadas (D9) | info |
| — | leguminosa → cereal | Beneficio de N (F1, F2) | info positiva |
| — | colza → trigo | Cultivo de quiebre (F3) | info positiva |

Cada aviso muestra su fuente y aclara que es una orientación general.

## 6. Pendiente

- Quedan ⚪: intervalos de esclerotinia (D3), arveja (D5), nematodos (D6), maíz sobre maíz (D7) y
  maíz tras soja (F1). Son fuentes extranjeras; conviene buscar equivalentes de INIA o confirmarlos
  con el experto.
- Definir con el experto el intervalo para colza sobre colza: INIA dice "no repetir" pero no da años.
- Confirmar con experto: intervalos, gravedades, y si avena y alfalfa/trébol entran en algún grupo
  (no se encontró evidencia y no se agregaron).
- Buscar recomendación específica de INIA para trigo sobre trigo y para girasol (no se encontró
  un intervalo en años).

## Fuentes

1. Guía para el manejo de la fusariosis de la espiga en trigo (INIA La Estanzuela, 2014): https://images.engormix.com/externalFiles/6_Trigo-alerta-oct2017-guia.pdf
2. Aapresid, "Mancha amarilla en trigo: una amenaza recurrente": https://www.aapresid.org.ar/es/novedades/68dfb6a91d71cd3b8a377c44
3. ITACyl, Esclerotinia en girasol: https://plagas.itacyl.es/esclerotinia-girasol
4. Syngenta, Rotación de cultivos (guía IPM): https://www.syngenta.es/plagas-enfermedades-y-malas-hierbas/rotacion-de-cultivos-guia-practica-ipm
5. Agrositio, Pudrición húmeda del tallo de soja: https://www.agrositio.com.ar/noticia/66243-importancia-y-manejo-de-la-pudricion-humeda-del-tallo-de-soja-por-sclerotinia.html
6. Agrometea, Sclerotinia en colza: https://agrometea.com/guia/enfermedades/sclerotinia-colza
7. Ivancovich y Lavilla, INTA Pergamino, enfermedades del girasol: https://images.engormix.com/externalFiles/6_INTA-ivancovich-girasol.pdf
8. Stewart, García, Kaspary y Mazzilli, INIA, Avances en control de Phoma en canola: https://inia.uy/sites/default/files/publications/2024-10/Avances-control-Phoma-en-Canola-Silvina-Stewart.pdf
9. MAPA España, Agricultura 1996 (Ascochyta en guisante): https://www.mapa.gob.es/ministerio/pags/Biblioteca/Revistas/pdf_Agri/Agri_1996_770_755_759.pdf
10. The Western Producer, "Disease management comes down to basics": https://www.producer.com/crops/disease-management-comes-down-to-basics/
11. Embrapa, nematodos en soja (cap. 9): https://www.alice.cnptia.embrapa.br/bitstream/doc/985986/1/cap.9.pdf
12. Revista Cultivar, rotación y nematodos: https://revistacultivar.com.br/noticias/rotacao-de-culturas-e-uma-das-indicacoes-para-controle-de-nematoides-fitoparasitos
13. Ernst et al., "Evaluación y rediseño de sistemas agrícolas en base a indicadores de sostenibilidad", informe final ANII FSA_1_2018_1_151930: https://redi.anii.org.uy/jspui/bitstream/20.500.12381/3606/2/Informe_final_publicable_FSA_1_2018_1_151930.pdf
14. UNLP, enfermedades del maíz: https://posgrado.agro.unlp.edu.ar/mod/resource/view.php?id=64546
15. Revista Agronomía y Ambiente (UBA), manchas foliares de maíz: https://nuevoagronomiayambiente.agro.uba.ar/index.php/AyA/es/article/view/172/130
16. INIA, "Análisis económico de rotaciones arroceras contrastantes", Arroz: Resultados experimentales 2020, Serie Técnica 257 p. 100–104: https://inia.uy/sites/default/files/publications/2024-10/ST-257-p100-104.pdf
17. Revista INIA 74 (arroz y agro-ecoeficiencia): https://www.inia.uy/sites/default/files/publications/2024-10/Revista-INIA-74-set-2023-12.pdf
18. Baethgen y Rubio, "Uso de modelos de simulación para evaluar los cambios en el contenido de carbono en el suelo", Revista INIA 65 (2021): https://inia.uy/sites/default/files/publications/2024-10/Revista-INIA-65-Junio-2021-17.pdf
19. Revista INIA 59, informe especial rotaciones: https://inia.uy/sites/default/files/publications/2024-10/Rev-INIA-59-Diciembre-2019-p-46-a-60.pdf
20. MGAP, Planes de uso y manejo de suelos: https://www.gub.uy/ministerio-ganaderia-agricultura-pesca/politicas-y-gestion/planes-uso-manejo-suelos
21. Agronomía y Ambiente (UBA), rotación soja-maíz: https://nuevoagronomiayambiente.agro.uba.ar/index.php/AyA/en/article/view/35/34
22. University of Illinois, "Corn after soy": https://aces.illinois.edu/node/2571
23. Revista INIA 74 (cultivos de servicio): https://www.inia.uy/sites/default/files/publications/2024-10/Revista-INIA-74-set-2023-22.pdf
24. Revista INIA 60 p. 71–74: https://inia.uy/sites/default/files/publications/2024-10/Rev-INIA-60-Marzo-2020-p-71-74.pdf
25. Dos Santos, Pereira, Lhamby y Reis, "Rotação de culturas VI", Pesquisa Agropecuária Brasileira (Embrapa): https://seer.sct.embrapa.br/index.php/pab/article/download/15036/8762
26. Embrapa, "Alelopatia do sorgo afeta a produtividade da soja": https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1172170/1/Alelopatia-do-sorgo-afeta-a-produtividade-da-soja.pdf
