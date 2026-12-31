// Las mismas fórmulas de sql/02 y sql/04. tests/ comprueba que ambos lados den lo mismo.
const SEGMENTOS = ['productivo', 'consumo', 'vivienda', 'microcredito', 'educativo'];
const suma = (o, segs, t) => segs.reduce((a, s) => a + (o[s][t] ?? 0), 0);
const entre = (a, b) => (b ? a / b : null);
// Estos llegan ya calculados desde SQL.
const DIRECTOS = { roe: 'roe', roa: 'roa', gasto: 'k', solvencia: 's' };
function valor(b, indicador, segmento, t) {
  if (!b || t < 0 || b.f[t] == null) return null;
  const segs = segmento === 'total' ? SEGMENTOS : [segmento];
  const bruta = suma(b.b, segs, t), mala = suma(b.i, segs, t);
  if (indicador === 'cartera') return bruta;
  if (indicador === 'morosidad') return entre(mala, bruta);
  if (indicador === 'temprana') return entre(suma(b.t, segs, t), bruta);
  if (indicador === 'liquidez') return entre(b.f[t], b.d[t]);
  if (indicador === 'depositos') return b.o[t];
  if (indicador === 'vista') return entre(b.v[t], b.o[t]);
  if (indicador in DIRECTOS) return b[DIRECTOS[indicador]][t];
  // Con casi nada de cartera improductiva la división se dispara y no informa.
  return mala < bruta * 0.001 ? null : entre(b.p[t], mala);
}
function causas(b, t) {
  const antes = t - 12, m1 = valor(b, 'morosidad', 'total', t), m0 = valor(b, 'morosidad', 'total', antes);
  if (m1 == null || m0 == null) return null;
  const T1 = suma(b.b, SEGMENTOS, t), T0 = suma(b.b, SEGMENTOS, antes);
  return SEGMENTOS.map((s) => {
    const p1 = b.b[s][t] / T1, p0 = b.b[s][antes] / T0;
    let a1 = entre(b.i[s][t], b.b[s][t]), a0 = entre(b.i[s][antes], b.b[s][antes]);
    a1 ??= a0 ?? 0; a0 ??= a1;
    return { segmento: s, mora: (p1 + p0) / 2 * (a1 - a0), mezcla: ((a1 + a0) / 2 - (m1 + m0) / 2) * (p1 - p0) };
  });
}
// Puesto de un banco en el mes: el 1 es el valor más alto.
function puesto(bancos, nombre, indicador, t) {
  const v = valor(bancos[nombre], indicador, 'total', t);
  if (v == null || nombre === 'Sistema') return null;
  const otros = Object.keys(bancos).filter((b) => b !== 'Sistema').map((b) => valor(bancos[b], indicador, 'total', t)).filter((x) => x != null);
  return [1 + otros.filter((x) => x > v).length, otros.length];
}
if (typeof module !== 'undefined') module.exports = { SEGMENTOS, valor, causas, puesto };
