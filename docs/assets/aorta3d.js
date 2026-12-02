/* 3D aorta viewer (WebGL, no library). The model is packed by src/beyond_the_clot/web.py:
 * uint16 positions, int8 normals and uint16 indices per part; parts are region surfaces, centerline pieces and rings.
 *
 *   var v = Aorta3D(canvas, pack);        // null when WebGL is not available
 *   var MVP = v.draw({az, target, viewH}, {part: 'root', glow: 0..1});
 *   v.project(MVP, pointInMetres, w, h)   // -> {x, y, ppm}
 *   v.dispose()
 * Model axes: x = patient left, y = superior, z = anterior, in metres. az = degrees from anterior towards patient left.
 */
function Aorta3D(canvas, pack) {
  'use strict';
  var gl = canvas.getContext('webgl', { antialias: true, alpha: false });
  if (!gl) return null;
  var M = pack.meta, s = atob(pack.b64), bin = new Uint8Array(s.length);
  for (var i = 0; i < s.length; i++) bin[i] = s.charCodeAt(i);
  var VS = 'attribute vec3 aPos; attribute vec3 aNor; uniform mat4 uMVP; uniform mat4 uMV; uniform mat3 uN; uniform vec3 uMin; uniform float uScale;' +
    'varying vec3 vN; varying vec3 vV;' +
    'void main(){ vec3 p = aPos * uScale + uMin; vec4 mv = uMV * vec4(p, 1.0); vV = -mv.xyz; vN = uN * aNor; gl_Position = uMVP * vec4(p, 1.0); }';
  var FS = 'precision mediump float; uniform vec3 uColor; uniform float uAlpha; uniform float uEmis; uniform float uGlow; varying vec3 vN; varying vec3 vV;' +
    'void main(){ vec3 n = normalize(vN); vec3 v = normalize(vV);' +
    ' float ndl = max(dot(n, normalize(vec3(-0.4, 0.6, 1.0))), 0.0);' +
    ' float hemi = mix(0.30, 1.0, 0.5 + 0.5 * n.y);' +
    ' float rim = pow(1.0 - max(dot(n, v), 0.0), 2.5);' +
    ' vec3 lit = uColor * (0.62 * hemi + 0.95 * ndl) + rim * 0.22 * uColor;' +
    ' vec3 c = mix(lit, uColor * 1.15, uEmis);' +
    ' c = c * (1.0 + 1.1 * uGlow) + uGlow * (0.10 + 0.35 * rim) * vec3(0.75, 0.65, 1.0);' +
    ' gl_FragColor = vec4(pow(clamp(c, 0.0, 1.0), vec3(0.4545)), uAlpha); }';
  function sh(type, src) { var o = gl.createShader(type); gl.shaderSource(o, src); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }
  var prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  gl.useProgram(prog);
  var aPos = gl.getAttribLocation(prog, 'aPos'), aNor = gl.getAttribLocation(prog, 'aNor'), U = {};
  ['uMVP', 'uMV', 'uN', 'uMin', 'uScale', 'uColor', 'uAlpha', 'uEmis', 'uGlow'].forEach(function (n) { U[n] = gl.getUniformLocation(prog, n); });
  function buf(target, r) { var b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, bin.subarray(r[0], r[0] + r[1]), gl.STATIC_DRAW); return b; }
  var posB = buf(gl.ARRAY_BUFFER, M.pos), norB = buf(gl.ARRAY_BUFFER, M.nor), idxB = buf(gl.ELEMENT_ARRAY_BUFFER, M.idx);
  gl.enableVertexAttribArray(aPos); gl.enableVertexAttribArray(aNor);
  gl.uniform3fv(U.uMin, M.min); gl.uniform1f(U.uScale, M.scale);
  function kind(k) { return M.parts.filter(function (p) { return p.kind === k; }); }
  var lines = kind('centerline'), rings = kind('ring'), surfs = kind('surface');

  function persp(fovy, asp, n, f) { var t = 1 / Math.tan(fovy / 2), o = new Float32Array(16); o[0] = t / asp; o[5] = t; o[10] = (f + n) / (n - f); o[11] = -1; o[14] = 2 * f * n / (n - f); return o; }
  function lookAt(e, c, u) {
    var zx = e[0] - c[0], zy = e[1] - c[1], zz = e[2] - c[2], l = Math.hypot(zx, zy, zz); zx /= l; zy /= l; zz /= l;
    var xx = u[1] * zz - u[2] * zy, xy = u[2] * zx - u[0] * zz, xz = u[0] * zy - u[1] * zx; l = Math.hypot(xx, xy, xz); xx /= l; xy /= l; xz /= l;
    var yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx, o = new Float32Array(16);
    o[0] = xx; o[1] = yx; o[2] = zx; o[4] = xy; o[5] = yy; o[6] = zy; o[8] = xz; o[9] = yz; o[10] = zz;
    o[12] = -(xx * e[0] + xy * e[1] + xz * e[2]); o[13] = -(yx * e[0] + yy * e[1] + yz * e[2]); o[14] = -(zx * e[0] + zy * e[1] + zz * e[2]); o[15] = 1; return o;
  }
  function mul(a, b) { var o = new Float32Array(16); for (var c = 0; c < 4; c++) for (var r = 0; r < 4; r++) { var v = 0; for (var k = 0; k < 4; k++) v += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = v; } return o; }
  function part(p, alpha, emis, glow, bright) {
    gl.bindBuffer(gl.ARRAY_BUFFER, posB); gl.vertexAttribPointer(aPos, 3, gl.UNSIGNED_SHORT, true, 6, p.v[0] * 6);
    gl.bindBuffer(gl.ARRAY_BUFFER, norB); gl.vertexAttribPointer(aNor, 3, gl.BYTE, true, 3, p.v[0] * 3);
    var k = bright || 1; gl.uniform3f(U.uColor, p.color[0] * k, p.color[1] * k, p.color[2] * k);
    gl.uniform1f(U.uAlpha, alpha); gl.uniform1f(U.uEmis, emis); gl.uniform1f(U.uGlow, glow);
    gl.drawElements(gl.TRIANGLES, p.i[1], gl.UNSIGNED_SHORT, p.i[0] * 2);
  }
  return {
    parts: M.parts,
    draw: function (cam, hi) {
      hi = hi || {};
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(0, 0.0706, 0.1804, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      var fov = 28 * Math.PI / 180, asp = canvas.width / canvas.height, dist = (cam.viewH / 2) / Math.tan(fov / 2), a = cam.az * Math.PI / 180, T = cam.target;
      var V = lookAt([T[0] + dist * Math.sin(a), T[1], T[2] + dist * Math.cos(a)], T, [0, 1, 0]), MVP = mul(persp(fov, asp, dist * 0.25, dist * 3), V);
      gl.uniformMatrix4fv(U.uMVP, false, MVP); gl.uniformMatrix4fv(U.uMV, false, V);
      gl.uniformMatrix3fv(U.uN, false, [V[0], V[1], V[2], V[4], V[5], V[6], V[8], V[9], V[10]]);
      gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK);
      gl.disable(gl.BLEND); gl.depthMask(true);
      lines.forEach(function (p) { part(p, 1, 0.9, 0); });
      var order = surfs.map(function (p) { return { p: p, z: V[2] * p.c[0] + V[6] * p.c[1] + V[10] * p.c[2] + V[14] }; }).sort(function (x, y) { return x.z - y.z; });
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      order.forEach(function (o) { var g = o.p.part === hi.part ? (hi.glow || 0) : 0; part(o.p, Math.min(0.95, o.p.alpha + 0.17 + 0.2 * g), 0, g, 1.25); });
      gl.disable(gl.BLEND); gl.depthMask(true);
      rings.forEach(function (p) { part(p, 1, 1, 0); });
      return MVP;
    },
    project: function (MVP, p, w, h) {
      var x = MVP[0] * p[0] + MVP[4] * p[1] + MVP[8] * p[2] + MVP[12], y = MVP[1] * p[0] + MVP[5] * p[1] + MVP[9] * p[2] + MVP[13], ww = MVP[3] * p[0] + MVP[7] * p[1] + MVP[11] * p[2] + MVP[15];
      return { x: (x / ww + 1) / 2 * w, y: (1 - y / ww) / 2 * h, ppm: MVP[5] / ww / 2 * h };
    },
    dispose: function () { var e = gl.getExtension('WEBGL_lose_context'); if (e) e.loseContext(); }
  };
}
