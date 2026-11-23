* =============================================================================
* RÉGIMEN DIFERENCIAL DE ACREDITACIÓN Y PRÁCTICA PEDAGÓGICA EN LAS LICENCIATURAS
* COLOMBIANAS, 2013-2023 — réplica en Stata de las estimaciones del policy paper
*
* Autor: Duvan Fernando Caleño Henao (MEPE, Universidad Externado de Colombia)
*
* Qué hace: estima, sobre los mismos paneles que construye Python, las ecuaciones
*   (1) estudio de eventos de la oferta (componente B)
*   (2) brecha condicionada de inserción, (3) acreditación, (4) cambio con efectos
*       fijos de programa (lambda), (5) grupos de exposición y (2b) modalidad (componente C)
*   (6) cohortes de antes y después del régimen a igual antigüedad (componente D)
*   la comparación con cada campo amplio de la CINE (Anexo 8), la asociación entre
*   acreditación y vinculación por grupo de exposición (A8.5) y cinco pruebas de robustez.
*
* Entradas (las produce `python ejecutar_todo.py`):
*   datos/paneles/panel_oferta.csv, panel_insercion.csv, panel_campos.csv,
*   panel_cohortes_antiguedad.csv
* Salidas:
*   salidas/stata/resultados_stata.csv   una fila por coeficiente (lo lee comparar_stata_python.py)
*   salidas/stata/analisis_policy_paper.log y figuras del estudio de eventos
*
* Especificación: mínimos cuadrados ponderados por graduados (aweights), efectos
* fijos como variables indicadoras y errores agrupados por institución, igual que
* statsmodels. Se usa -regress- y no -reghdfe- para que la corrección de grados de
* libertad coincida con la de Python; reghdfe da coeficientes idénticos y errores
* estándar levemente menores cuando los efectos fijos están anidados en el conglomerado.
*
* ADVERTENCIA: este archivo no se ha ejecutado en Stata. Los resultados de referencia
* son los de Python (salidas_referencia/); compárelos con comparar_stata_python.py.
* Requiere Stata 17 o superior (SE o MP para las regresiones con efecto fijo de programa;
* en Stata/BE ponga global reghdfe 1). coefplot (ssc install coefplot) solo para las figuras.
* =============================================================================
version 17
clear all
set more off
set varabbrev off

* --- AJUSTAR: carpeta raíz del proyecto (la que contiene codigo/, datos/ y salidas/)
global raiz "C:/ruta/a/Codigo_policy_paper_licenciaturas"
global pan  "$raiz/datos/paneles"
global sal  "$raiz/salidas/stata"
* 1 = usar reghdfe (ssc install reghdfe) en las regresiones con efecto fijo de programa, necesario en Stata/BE,
*     que no admite tantas variables indicadoras; los coeficientes no cambian y los errores estándar bajan levemente
global reghdfe 0
capture mkdir "$raiz/salidas"
capture mkdir "$sal"
capture log close
log using "$sal/analisis_policy_paper.log", replace text

* --- archivo de resultados
tempname R
postfile `R' str12 bloque str60 comparacion str14 resultado str60 ecuacion str40 termino ///
    double(coef ee p) long n using "$sal/resultados_stata.dta", replace

capture program drop guarda
program define guarda
    * guarda bloque comparacion resultado ecuacion termino_python termino_stata
    args h bloque comp res ecu term sterm
    local b  = _b[`sterm']
    local se = _se[`sterm']
    local df = e(df_r)
    if missing(`df') local p = 2 * normal(-abs(`b' / `se'))
    else local p = 2 * ttail(`df', abs(`b' / `se'))
    post `h' ("`bloque'") ("`comp'") ("`res'") ("`ecu'") ("`term'") (`b') (`se') (`p') (e(N))
end

* =============================================================================
* COMPONENTE B. Ecuación (1): estudio de eventos de la oferta
*   y(g,t) = alfa(g) + delta(t) + sum_k beta_k [Lic(g) x 1(t = k)] + e(g,t),  k != 2014
*   celda g = grupo x familia disciplinar x departamento; panel balanceado 2010-2023;
*   errores agrupados por departamento
* =============================================================================
foreach comp in par administracion {
    import delimited using "$pan/panel_oferta.csv", clear varnames(1) encoding(utf-8) bindquote(strict) case(preserve)
    keep if inlist(grupo, "licenciatura", "`comp'")
    gen deptotxt = depto_prog_arm
    replace deptotxt = "ND" if deptotxt == ""
    gen celda_txt = grupo + "|" + familia + "|" + deptotxt
    collapse (sum) primer_curso programas = activo matriculados (max) lic, by(celda_txt deptotxt anio)
    egen celda = group(celda_txt)
    fillin celda anio
    foreach v in primer_curso programas matriculados {
        replace `v' = 0 if missing(`v')
    }
    bysort celda (lic): replace lic = lic[1] if missing(lic)
    bysort celda (deptotxt): replace deptotxt = deptotxt[_N]
    egen depto = group(deptotxt)
    gen log_primer_curso = ln(1 + primer_curso)
    gen log_matriculados = ln(1 + matriculados)
    local terms ""
    forvalues k = 2010/2023 {
        if `k' != 2014 {
            gen lic_`k' = lic * (anio == `k')
            local terms "`terms' lic_`k'"
        }
    }
    gen lic_E1 = lic * inrange(anio, 2016, 2017)
    gen lic_E2 = lic * inrange(anio, 2018, 2019)
    gen lic_E3 = lic * inrange(anio, 2020, 2023)
    foreach y in log_primer_curso log_matriculados programas {
        regress `y' `terms' i.celda i.anio, vce(cluster depto)
        forvalues k = 2010/2023 {
            if `k' != 2014 guarda `R' "B" "`comp'" "`y'" "(1) estudio de eventos" "`k'" "lic_`k'"
        }
        display as text "Tendencias previas 2010-2013 (`comp', `y'):"
        test lic_2010 lic_2011 lic_2012 lic_2013
        capture noisily {
            coefplot, keep(lic_*) vertical yline(0) xline(4.5, lpattern(dot)) ///
                title("Licenciaturas frente a `comp': `y' (referencia 2014)", size(medsmall)) graphregion(color(white))
            graph export "$sal/B_`comp'_`y'.png", replace width(1600)
        }
        regress `y' lic_E1 lic_E2 lic_E3 i.celda i.anio, vce(cluster depto)
        foreach e in E1 E2 E3 {
            guarda `R' "B_etapas" "`comp'" "`y'" "(1) etapas regulatorias" "lic_`e'" "lic_`e'"
        }
    }
}

* =============================================================================
* COMPONENTE C. Ecuaciones (2) a (5) y (2b): inserción de los recién graduados
*   programa x cohorte 2019-2022; programas con 10 o más graduados; WLS por graduados;
*   errores agrupados por institución; controles: modalidad, sector, departamento,
*   log de graduados y cohorte; efecto fijo de familia disciplinar frente a los pares
* =============================================================================
import delimited using "$pan/panel_insercion.csv", clear varnames(1) encoding(utf-8) bindquote(strict) case(preserve)
replace depto_prog_arm = "ND" if depto_prog_arm == ""
encode familia,       gen(fam)
encode modalidad,     gen(modal)
encode depto_prog_arm, gen(depto)
egen ies  = group(codigo_ies)
egen prog = group(codigo_programa)
gen ln_grad = ln(graduados)
gen lic_E1 = lic * (exposicion == "E1")
gen lic_E2 = lic * (exposicion == "E2")
gen lic_E3 = lic * (exposicion == "E3")
gen lic_presencial = lic * (modalidad == "Presencial")
gen lic_distancia_virtual = lic * inlist(modalidad, "Distancia", "Virtual")
save "$sal/panel_insercion_stata.dta", replace

global CTRL "i.modal oficial i.depto ln_grad i.cohorte"
foreach comp in par administracion {
    if "`comp'" == "par" {
        local M `"inlist(grupo, "licenciatura", "par") & familia != "Sin par" & graduados >= 10"'
        local F "i.fam"
    }
    else {
        local M `"inlist(grupo, "licenciatura", "administracion") & graduados >= 10"'
        local F ""
    }
    foreach y in tasa ibc_medio prop_mas_1_5 {
        local X = cond("`y'" == "tasa", "", "& cotizantes > 0")
        * (2) brecha condicionada
        regress `y' lic `F' $CTRL [aw = graduados] if `M' `X' & !missing(`y'), vce(cluster ies)
        guarda `R' "C" "`comp'" "`y'" "(2) brecha condicionada" "lic" "lic"
        display as text "Efecto mínimo detectable (5 %, potencia 80 %): " 2.8 * _se[lic]
        * (3) acreditación e interacción, cohortes 2021-2022
        regress `y' c.lic##c.acreditado `F' $CTRL [aw = graduados] if `M' `X' & !missing(`y') & cohorte >= 2021 & !missing(acreditado), vce(cluster ies)
        guarda `R' "C" "`comp'" "`y'" "(3) acreditación, cohortes 2021-2022" "lic" "lic"
        guarda `R' "C" "`comp'" "`y'" "(3) acreditación, cohortes 2021-2022" "acreditado" "acreditado"
        guarda `R' "C" "`comp'" "`y'" "(3) acreditación, cohortes 2021-2022" "lic:acreditado" "c.lic#c.acreditado"
        * (4) efectos fijos de programa: cambio de la brecha en las cohortes potencialmente expuestas (lambda)
        if $reghdfe reghdfe `y' c.lic#c.post [aw = graduados] if `M' `X' & !missing(`y'), absorb(prog cohorte) vce(cluster ies)
        else regress `y' c.lic#c.post i.prog i.cohorte [aw = graduados] if `M' `X' & !missing(`y'), vce(cluster ies)
        guarda `R' "C" "`comp'" "`y'" "(4) EF programa, Post" "lic:post" "c.lic#c.post"
        * (5) grupos de exposición
        regress `y' lic_E1 lic_E2 lic_E3 `F' $CTRL [aw = graduados] if `M' `X' & !missing(`y'), vce(cluster ies)
        foreach e in E1 E2 E3 {
            guarda `R' "C" "`comp'" "`y'" "(5) exposición" "lic_`e'" "lic_`e'"
        }
        * (2b) heterogeneidad por modalidad
        regress `y' lic_presencial lic_distancia_virtual `F' $CTRL [aw = graduados] if `M' `X' & !missing(`y'), vce(cluster ies)
        guarda `R' "C" "`comp'" "`y'" "(2b) heterogeneidad por modalidad" "lic_presencial" "lic_presencial"
        guarda `R' "C" "`comp'" "`y'" "(2b) heterogeneidad por modalidad" "lic_distancia_virtual" "lic_distancia_virtual"
    }
}

* --- robustez seleccionada (las demás, con bootstrap y dos vías, están en Python)
local M `"inlist(grupo, "licenciatura", "par") & familia != "Sin par" & graduados >= 10"'
regress tasa lic i.fam $CTRL [aw = graduados] if `M' & cohorte != 2019, vce(cluster ies)
guarda `R' "R" "par" "tasa" "R3 sin cohorte 2019" "lic" "lic"
regress tasa lic i.fam $CTRL [aw = graduados] if `M', vce(cluster depto)
guarda `R' "R" "par" "tasa" "R5 EE por departamento" "lic" "lic"
regress tasa lic i.fam $CTRL [aw = graduados] if `M' & en_cierre != 1, vce(cluster ies)
guarda `R' "R" "par" "tasa" "R7 sin programas en cierre" "lic" "lic"
if $reghdfe reghdfe tasa c.lic#c.post22 [aw = graduados] if `M', absorb(prog cohorte) vce(cluster ies)
else regress tasa c.lic#c.post22 i.prog i.cohorte [aw = graduados] if `M', vce(cluster ies)
guarda `R' "R" "par" "tasa" "R10 Post solo 2022" "lic:post22" "c.lic#c.post22"
fracreg logit tasa_trunc lic i.fam $CTRL [pw = graduados] if `M', vce(cluster ies)
margins, dydx(lic) post
guarda `R' "R" "par" "tasa" "R9 fraccional (efecto marginal)" "lic" "lic"

* =============================================================================
* ACREDITACIÓN POR GRUPO DE EXPOSICIÓN (Anexo 8, A8.5): licenciaturas, cohortes 2021-2022
* =============================================================================
use "$sal/panel_insercion_stata.dta", clear
keep if lic == 1 & cohorte >= 2021 & graduados >= 10 & !missing(acreditado) & !missing(tasa)
encode exposicion, gen(expo)
foreach e in E1 E2 E3 {
    gen ac_`e' = (exposicion == "`e'") * (acreditado == 1)
}
foreach y in tasa ibc_medio {
    local X = cond("`y'" == "tasa", "", "& cotizantes > 0")
    regress `y' ac_E1 ac_E2 ac_E3 i.expo i.fam $CTRL [aw = graduados] if !missing(`y') `X', vce(cluster ies)
    foreach e in E1 E2 E3 {
        guarda `R' "X" "exposicion" "`y'" "acreditación por exposición" "`e'" "ac_`e'"
    }
    lincom ac_E1 - ac_E2
    lincom ac_E1 - ac_E3
    regress `y' acreditado i.expo i.fam $CTRL [aw = graduados] if !missing(`y') `X', vce(cluster ies)
    guarda `R' "X" "exposicion" "`y'" "acreditación por exposición" "Todas" "acreditado"
}

* =============================================================================
* COMPONENTE D. Ecuación (6): cohortes 2011-2022 a igual antigüedad desde el grado
*   y(p,c,t) = sum_e theta_e [Lic x Etapa_e] + kappa(t - c) x Lic + delta(t) + mu(f) + X'theta + e
*   etapas: antes 2011-2014, referencia 2015-2016, durante 2017-2019, después 2020-2022;
*   cortes 2020-2023; antigüedad (t - c) de 1 a 12 años con efecto propio para las licenciaturas
* =============================================================================
import delimited using "$pan/panel_cohortes_antiguedad.csv", clear varnames(1) encoding(utf-8) bindquote(strict) case(preserve)
replace depto_prog_arm = "ND" if depto_prog_arm == ""
encode familia,        gen(fam)
encode modalidad,      gen(modal)
encode depto_prog_arm, gen(depto)
egen ies = group(codigo_ies)
gen ln_grad = ln(graduados)
global CTRL6 "i.lag##c.lic i.corte i.modal oficial i.depto ln_grad"
foreach comp in pares administracion {
    if "`comp'" == "pares" {
        local M `"inlist(grupo, "licenciatura", "par") & familia != "Sin par""'
        local F "i.fam"
    }
    else {
        local M `"inlist(grupo, "licenciatura", "administracion")"'
        local F ""
    }
    foreach y in tasa ibc_medio mas15 {
        if "`y'" == "tasa" local W "graduados"
        else local W "cotizantes"
        local X = cond("`y'" == "tasa", "", "& cotizantes > 0")
        regress `y' lic E_antes E_durante E_despues $CTRL6 `F' [aw = `W'] if `M' `X' & !missing(`y'), vce(cluster ies)
        foreach e in antes durante despues {
            guarda `R' "D" "`comp'" "`y'" "(6) cohortes a igual antigüedad" "`e'" "E_`e'"
        }
    }
}
* coeficientes por cohorte frente a los pares (referencia 2016), Figura A5
local M `"inlist(grupo, "licenciatura", "par") & familia != "Sin par""'
local C ""
forvalues a = 2011/2022 {
    if `a' != 2016 local C "`C' C`a'"
}
regress tasa lic `C' $CTRL6 i.fam [aw = graduados] if `M', vce(cluster ies)
forvalues a = 2011/2022 {
    if `a' != 2016 guarda `R' "D_cohorte" "pares" "tasa" "(6) por cohorte, referencia 2016" "`a'" "C`a'"
}

* =============================================================================
* ANEXO 8. Licenciaturas frente a cada campo amplio de la CINE (cohortes 2019-2022)
*   brecha: y = lic + modalidad + sector + log graduados + cohorte + departamento
*   cambio: y = lic x Post + cohorte + efecto fijo de programa
* =============================================================================
import delimited using "$pan/panel_campos.csv", clear varnames(1) encoding(utf-8) bindquote(strict) case(preserve)
keep if graduados >= 10
replace depto = "ND" if depto == ""
encode modalidad, gen(modal)
encode depto,     gen(dep)
egen ies  = group(codigo_ies)
egen prog = group(codigo_programa)
gen ln_grad = ln(graduados)
gen licpost = lic * post
levelsof campo2 if !inlist(campo2, "Licenciaturas", "Educación (no licenciaturas)"), local(campos)
local campos `"`campos' "Todos los demás campos""'
foreach c of local campos {
    if "`c'" == "Todos los demás campos" local S "1"
    else local S `"(lic == 1 | campo2 == "`c'")"'
    foreach y in tasa ibc_medio {
        regress `y' lic i.modal oficial ln_grad i.cohorte i.dep [aw = graduados] if `S' & !missing(`y'), vce(cluster ies)
        guarda `R' "K" "`c'" "`y'" "brecha" "lic" "lic"
        if $reghdfe reghdfe `y' licpost [aw = graduados] if `S' & !missing(`y'), absorb(prog cohorte) vce(cluster ies)
        else regress `y' licpost i.cohorte i.prog [aw = graduados] if `S' & !missing(`y'), vce(cluster ies)
        guarda `R' "K" "`c'" "`y'" "cambio" "licpost" "licpost"
    }
}

* =============================================================================
postclose `R'
use "$sal/resultados_stata.dta", clear
export delimited using "$sal/resultados_stata.csv", replace
list bloque comparacion resultado ecuacion termino coef ee n if inlist(bloque, "C", "D") & resultado == "tasa", noobs sepby(bloque)
log close
