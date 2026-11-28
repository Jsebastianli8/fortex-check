/**
 * fortex.js — Client-side utilities for Fortex-Check
 * Handles: DataTables init, Charts, Heatmap renderer, Modal, Alerts auto-dismiss
 */

document.addEventListener('DOMContentLoaded', () => {
  initAlerts();
  initDropzone();
  initModals();
});

/* ──────────────────────────────────────────────
   AUTO-DISMISS ALERTS
   ────────────────────────────────────────────── */
function initAlerts() {
  document.querySelectorAll('.fx-alert[data-autohide]').forEach(el => {
    setTimeout(() => {
      el.style.transition = 'opacity 0.4s ease';
      el.style.opacity = '0';
      setTimeout(() => el.remove(), 400);
    }, 4000);
  });
}

/* ──────────────────────────────────────────────
   DROPZONE DRAG & DROP
   ────────────────────────────────────────────── */
function initDropzone() {
  const zones = document.querySelectorAll('.fx-dropzone');
  zones.forEach(zone => {
    zone.addEventListener('dragover', e => {
      e.preventDefault();
      zone.classList.add('drag-over');
    });
    zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
    zone.addEventListener('drop', e => {
      e.preventDefault();
      zone.classList.remove('drag-over');
      const input = zone.querySelector('input[type="file"]');
      if (input && e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        const label = zone.querySelector('.fx-dropzone-text');
        if (label) label.textContent = `Archivo: ${e.dataTransfer.files[0].name}`;
      }
    });
    // También actualizar label al seleccionar via click
    const input = zone.querySelector('input[type="file"]');
    if (input) {
      input.addEventListener('change', () => {
        const label = zone.querySelector('.fx-dropzone-text');
        if (label && input.files[0]) label.textContent = `Archivo: ${input.files[0].name}`;
      });
    }
  });
}

/* ──────────────────────────────────────────────
   MODALS
   ────────────────────────────────────────────── */
function initModals() {
  // Abrir
  document.querySelectorAll('[data-modal]').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.getElementById(btn.dataset.modal);
      if (target) target.classList.add('active');
    });
  });
  // Cerrar al hacer click en overlay
  document.querySelectorAll('.fx-modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', e => {
      if (e.target === overlay) overlay.classList.remove('active');
    });
  });
  // Cerrar con botón X
  document.querySelectorAll('[data-modal-close]').forEach(btn => {
    btn.addEventListener('click', () => {
      btn.closest('.fx-modal-overlay').classList.remove('active');
    });
  });
}

function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('active');
}
function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove('active');
}

/* ──────────────────────────────────────────────
   DATATABLES — Inicialización estándar
   ────────────────────────────────────────────── */
function initDataTable(selector, options = {}) {
  if (typeof $ === 'undefined' || !$.fn.DataTable) return;
  const defaults = {
    language: {
      url: 'https://cdn.datatables.net/plug-ins/1.13.7/i18n/es-ES.json',
    },
    pageLength: 50,
    responsive: true,
    dom: '<"fx-dt-top"lf>rt<"fx-dt-bottom"ip>',
  };
  return $(selector).DataTable({ ...defaults, ...options });
}

/* ──────────────────────────────────────────────
   CHART.JS — Gráfico de Barras
   ────────────────────────────────────────────── */
function renderBarChart(canvasId, data) {
  const ctx = document.getElementById(canvasId);
  if (!ctx || typeof Chart === 'undefined') return;

  return new Chart(ctx, {
    type: 'bar',
    data: {
      labels: data.labels,
      datasets: [
        {
          label: 'Presentes',
          data: data.presentes,
          backgroundColor: 'rgba(34,197,94,0.7)',
          borderColor: 'rgba(34,197,94,1)',
          borderWidth: 1,
          borderRadius: 4,
        },
        {
          label: 'Tardanzas',
          data: data.tardanzas,
          backgroundColor: 'rgba(245,158,11,0.7)',
          borderColor: 'rgba(245,158,11,1)',
          borderWidth: 1,
          borderRadius: 4,
        },
        {
          label: 'Faltas',
          data: data.faltas,
          backgroundColor: 'rgba(239,68,68,0.7)',
          borderColor: 'rgba(239,68,68,1)',
          borderWidth: 1,
          borderRadius: 4,
        },
        {
          label: 'Justificados',
          data: data.justificados,
          backgroundColor: 'rgba(56,189,248,0.7)',
          borderColor: 'rgba(56,189,248,1)',
          borderWidth: 1,
          borderRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: { color: '#8b949e', font: { family: 'Inter', size: 12 } },
        },
        tooltip: {
          backgroundColor: '#161b22',
          borderColor: '#30363d',
          borderWidth: 1,
          titleColor: '#e6edf3',
          bodyColor: '#8b949e',
        },
      },
      scales: {
        x: {
          ticks: { color: '#8b949e', font: { family: 'Inter', size: 11 } },
          grid:  { color: 'rgba(48,54,61,0.5)' },
        },
        y: {
          ticks: { color: '#8b949e', font: { family: 'Inter', size: 11 } },
          grid:  { color: 'rgba(48,54,61,0.5)' },
          beginAtZero: true,
        },
      },
    },
  });
}

/* ──────────────────────────────────────────────
   HEATMAP CSS-GRID RENDERER
   ────────────────────────────────────────────── */
function renderHeatmap(containerId, data) {
  const container = document.getElementById(containerId);
  if (!container || !data) return;

  const { campanas, dias, data: matriz } = data;
  if (!campanas.length) {
    container.innerHTML = '<p style="color:var(--text-muted);text-align:center;padding:20px">Sin datos para el período seleccionado</p>';
    return;
  }

  // Header de días
  let html = '<div class="heatmap-label-row"><div style="min-width:90px"></div>';
  dias.forEach(d => {
    html += `<div class="heatmap-day-label">${d}</div>`;
  });
  html += '</div>';

  // Filas por campaña
  campanas.forEach((campana, ci) => {
    html += `<div class="heatmap-row">
      <div class="heatmap-row-label">${campana}</div>`;
    dias.forEach((_, di) => {
      const val = matriz[ci][di];
      const heat = val === 0 ? 0 : Math.min(5, Math.ceil(val / 2));
      html += `<div class="heatmap-cell heat-${heat}" 
                    title="${campana} — Día ${dias[di]}: ${val} ausencias">${val || ''}</div>`;
    });
    html += '</div>';
  });

  container.innerHTML = html;
}

/* ──────────────────────────────────────────────
   MODAL DE DETALLE DE LOG
   ────────────────────────────────────────────── */
async function verDetalleLog(logId) {
  try {
    const resp = await fetch(`/logs/api/${logId}`);
    if (!resp.ok) throw new Error('Error al obtener el log');
    const log = await resp.json();

    const before = document.getElementById('diff-before');
    const after  = document.getElementById('diff-after');
    const desc   = document.getElementById('log-descripcion');

    if (desc) desc.textContent = log.descripcion;
    if (before) before.textContent = log.valor_anterior
      ? JSON.stringify(log.valor_anterior, null, 2) : '(sin valor anterior)';
    if (after)  after.textContent = log.valor_nuevo
      ? JSON.stringify(log.valor_nuevo,  null, 2) : '(sin valor nuevo)';

    openModal('modal-log-detalle');
  } catch (e) {
    alert('No se pudo cargar el detalle del log: ' + e.message);
  }
}

/* ──────────────────────────────────────────────
   SIDEBAR TOGGLE (mobile)
   ────────────────────────────────────────────── */
function toggleSidebar() {
  document.querySelector('.fx-sidebar').classList.toggle('open');
}

/* ══════════════════════════════════════════════════════════════
   MÓDULO LiveAttendanceTracker
   Realiza polling del endpoint /archivos/api/asistencias/recientes 
   cada cierto intervalo e inyecta dinámicamente las nuevas marcaciones
   en la tabla del Dashboard sin recargar la página.
   ══════════════════════════════════════════════════════════════ */

const LiveAttendanceTracker = (() => {
  let knownIds = new Set();
  let tableBody = null;
  let intervalId = null;
  const POLLING_INTERVAL_MS = 5000; // 5 segundos

  function showToast(asistencia) {
    const container = document.getElementById('fx-toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = 'fx-toast';
    
    const isRegistered = asistencia.empleado_nombre && asistencia.empleado_nombre !== 'Usuario No Registrado';
    let message = '';
    if (isRegistered) {
      message = `📢 ¡Nueva Marcación! ${asistencia.empleado_nombre} - ${asistencia.hora_marca}`;
    } else {
      message = `📢 ¡Marcación Cruda! ID: ${asistencia.biometrico_id || 'Desconocido'} - ${asistencia.hora_marca}`;
    }
    
    toast.textContent = message;
    container.appendChild(toast);
    
    // Animate transition entry
    setTimeout(() => {
      toast.classList.add('show');
    }, 10);
    
    // Fade out and remove after 4 seconds
    setTimeout(() => {
      toast.classList.remove('show');
      setTimeout(() => {
        toast.remove();
      }, 400);
    }, 4000);
  }

  function injectRow(asistencia) {
    if (!tableBody) return;
    
    const tr = document.createElement('tr');
    tr.className = 'fx-new-row-highlight'; // se puede usar para animación CSS
    
    // Asumimos columnas: ID, Nombre, Campaña, Hora, Tipo, Fuente
    let tipoClase = asistencia.tipo_marca === 'entrada' ? 'text-success' : 'text-danger';
    
    tr.innerHTML = `
      <td>${asistencia.id}</td>
      <td><strong>${asistencia.empleado_nombre}</strong></td>
      <td>${asistencia.campana}</td>
      <td>${asistencia.hora_marca}</td>
      <td class="${tipoClase}">${asistencia.tipo_marca.toUpperCase()}</td>
      <td><span class="fx-badge fx-badge-outline">${asistencia.fuente}</span></td>
    `;
    
    // Insertar al inicio de la tabla
    tableBody.insertBefore(tr, tableBody.firstChild);
    
    // Opcional: limpiar efecto de highlight después de 2s
    setTimeout(() => {
      tr.classList.remove('fx-new-row-highlight');
      tr.style.transition = 'background-color 2s ease';
      tr.style.backgroundColor = 'transparent';
    }, 2000);
  }

  async function fetchRecientes() {
    try {
      const resp = await fetch('/archivos/api/asistencias/recientes');
      if (!resp.ok) return;
      
      const res = await resp.json();
      if (res.ok && res.data) {
        // Recorremos de atrás hacia adelante para insertar en orden correcto
        const marcaciones = res.data.reverse();
        
        let initialLoad = (knownIds.size === 0);

        marcaciones.forEach(asis => {
          if (!knownIds.has(asis.id)) {
            // Es nuevo, inyectar y mostrar toast solo si no es la carga inicial
            if (!initialLoad) {
               injectRow(asis);
               showToast(asis);
            }
            knownIds.add(asis.id);
          }
        });
      }
    } catch (err) {
      console.error('Error al consultar asistencias recientes:', err);
    }
  }

  function init() {
    const sidebar = document.getElementById('sidebar');
    if (!sidebar) return; // Si no hay sidebar, probablemente no está autenticado o en pantalla de login

    // Buscar la tabla donde inyectar. (Ajustar selector según HTML)
    tableBody = document.querySelector('#tabla-asistencias tbody') || document.querySelector('.fx-table tbody');
    
    // Crear el contenedor de Toasts en el sidebar si no existe
    let container = document.getElementById('fx-toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'fx-toast-container';
      container.className = 'fx-toast-container';
      const footer = sidebar.querySelector('.fx-sidebar-footer');
      if (footer) {
        sidebar.insertBefore(container, footer);
      } else {
        sidebar.appendChild(container);
      }
    }
    
    // Hacer una primera llamada inmediata para llenar los knownIds sin animaciones
    fetchRecientes().then(() => {
      // Luego, iniciar el polling
      intervalId = setInterval(fetchRecientes, POLLING_INTERVAL_MS);
    });
  }

  return { init };
})();

document.addEventListener('DOMContentLoaded', () => {
  LiveAttendanceTracker.init();
});

/* ══════════════════════════════════════════════════════════════
   MÓDULO ImportPersonalUI
   Gestiona la importación masiva de personal desde un Excel.
   Reutiliza el sistema de modales SVG de BiometricoUI.
   Endpoint destino: POST /archivos/importar-excel-personal
   ══════════════════════════════════════════════════════════════ */

const ImportPersonalUI = (() => {

  // ── Referencias DOM ──────────────────────────────────────────
  let btnImportar     = null;   // #btn-importar-excel
  let btnIcon         = null;   // #btn-excel-icon
  let btnText         = null;   // #btn-excel-text
  let inputArchivo    = null;   // #archivo_excel
  let dropzoneText    = null;   // #excel-dropzone-text
  let erroresPanel    = null;   // #excel-errores-panel
  let erroresCount    = null;   // #excel-errores-count
  let erroresLista    = null;   // #excel-errores-lista

  // Refs al modal compartido con BiometricoUI
  let modalTitle      = null;
  let modalHeading    = null;
  let modalDetail     = null;
  let modalVerLink    = null;
  let animSuccess     = null;
  let animError       = null;

  // ── Estado del botón ─────────────────────────────────────────

  function setBtnLoading() {
    btnImportar.disabled  = true;
    if (btnIcon) btnIcon.className = 'btn-spinner';
    if (btnText) btnText.textContent = ' Procesando Excel...';
  }

  function resetBtn() {
    btnImportar.disabled  = false;
    if (btnIcon) btnIcon.className = 'bi bi-cloud-upload-fill';
    if (btnText) btnText.textContent = 'Importar Personal';
  }

  // ── Helpers de modal ─────────────────────────────────────────

  function _cloneAnim(el) {
    if (!el) return el;
    const clone = el.cloneNode(true);
    el.parentNode.replaceChild(clone, el);
    return clone;
  }

  function showSuccess(registrados, actualizados, erroresFila) {
    // Actualizar contenido del modal
    if (modalTitle)   modalTitle.textContent = '✓ Importación completada';
    if (modalHeading) {
      modalHeading.style.color = 'var(--success)';
      modalHeading.textContent =
        `${registrados} nuevos · ${actualizados} actualizados`;
    }
    if (modalDetail) {
      modalDetail.textContent = erroresFila.length > 0
        ? `${erroresFila.length} fila(s) con advertencias — revisa el detalle abajo.`
        : 'Todos los registros se procesaron correctamente.';
    }
    if (modalVerLink) modalVerLink.style.display = 'none';  // no es la vista de asistencias

    // SVG check
    animSuccess = _cloneAnim(animSuccess);
    animError   = _cloneAnim(animError);
    if (animSuccess) animSuccess.style.display = '';
    if (animError)   animError.style.display   = 'none';

    openModal('modal-biometrico-result');
  }

  function showError(mensaje, colsFaltantes) {
    if (modalTitle)   modalTitle.textContent = '✕ No se pudo importar';
    if (modalHeading) {
      modalHeading.style.color = 'var(--danger)';
      modalHeading.textContent = 'Error en el archivo';
    }

    let detalle = mensaje || 'Error desconocido.';
    if (colsFaltantes && colsFaltantes.length > 0) {
      detalle += `\n\nColumnas faltantes: ${colsFaltantes.join(', ')}`;
    }
    if (modalDetail) modalDetail.textContent = detalle;
    if (modalVerLink) modalVerLink.style.display = 'none';

    // SVG cruz
    animSuccess = _cloneAnim(animSuccess);
    animError   = _cloneAnim(animError);
    if (animSuccess) animSuccess.style.display = 'none';
    if (animError)   animError.style.display   = '';

    openModal('modal-biometrico-result');
  }

  // ── Renderiza el acordeón de errores de fila ─────────────────

  function renderErroresFila(erroresFila) {
    if (!erroresPanel || !erroresCount || !erroresLista) return;

    if (!erroresFila || erroresFila.length === 0) {
      erroresPanel.style.display = 'none';
      return;
    }

    erroresPanel.style.display = '';
    erroresCount.textContent = `${erroresFila.length} fila(s) con advertencias`;

    erroresLista.innerHTML = erroresFila.map(e => {
      const fila = e.fila   ? `Fila ${e.fila}` : '';
      const dni  = e.dni    ? ` [DNI: ${e.dni}]` : '';
      const err  = e.error  || 'Error desconocido';
      return `<div style="padding:2px 0;border-bottom:1px solid rgba(255,255,255,0.05);">
                <span style="color:var(--warning);">⚠ ${fila}${dni}</span>
                — ${err}
              </div>`;
    }).join('');
  }

  // ── Handler principal ─────────────────────────────────────────

  async function handleImportar() {
    // Validar que se haya seleccionado un archivo
    const archivo = inputArchivo?.files?.[0];
    if (!archivo) {
      showError('Debes seleccionar un archivo Excel (.xlsx o .xls) antes de continuar.', []);
      return;
    }

    const ext = archivo.name.split('.').pop().toLowerCase();
    if (!['xlsx', 'xls'].includes(ext)) {
      showError(`Formato no permitido: ".${ext}". Solo se aceptan archivos .xlsx o .xls.`, []);
      return;
    }

    // Iniciar estado de carga
    setBtnLoading();
    if (erroresPanel) erroresPanel.style.display = 'none';

    let success = false;

    try {
      // ── Construir FormData ────────────────────────────────────
      const fd = new FormData();
      fd.append('archivo_excel', archivo);

      // ── Timeout de seguridad para archivos grandes ───────────
      const controller = new AbortController();
      const timerId    = setTimeout(() => controller.abort(), 60_000); // 60s max

      const resp = await fetch('/archivos/importar-excel-personal', {
        method:  'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        body:    fd,
        signal:  controller.signal,
      });

      clearTimeout(timerId);

      const data = await resp.json();

      if (resp.ok && data.ok) {
        // ── ÉXITO ─────────────────────────────────────────────
        renderErroresFila(data.errores_fila || []);
        showSuccess(data.registrados ?? 0, data.actualizados ?? 0, data.errores_fila || []);
        success = true;

        // Limpiar el input de archivo tras éxito
        if (inputArchivo)  inputArchivo.value  = '';
        if (dropzoneText)  dropzoneText.textContent = 'Arrastra el archivo Excel aquí o haz clic para seleccionar';

        // Rehabilitar botón después de 3s
        setTimeout(resetBtn, 3000);

      } else {
        // ── ERROR DE VALIDACIÓN (columnas, formato, etc.) ──────
        const msg  = data.error              || 'Error desconocido del servidor.';
        const cols = data.columnas_faltantes || [];
        showError(msg, cols);
      }

    } catch (err) {
      // ── CATCH: red, timeout, abort ───────────────────────────
      let msg;
      if (err.name === 'AbortError') {
        msg = 'Tiempo de espera agotado (60s). El archivo puede ser muy grande o la conexión es lenta.';
      } else {
        msg = err.message || 'Error de red desconocido.';
      }
      showError(msg, []);

    } finally {
      // ── FINALLY: GARANTÍA — el botón siempre se libera ──────
      if (!success) resetBtn();
    }
  }

  // ── Inicialización ───────────────────────────────────────────

  function init() {
    btnImportar = document.getElementById('btn-importar-excel');
    if (!btnImportar) return;  // No estamos en esta página

    btnIcon      = document.getElementById('btn-excel-icon');
    btnText      = document.getElementById('btn-excel-text');
    inputArchivo = document.getElementById('archivo_excel');
    dropzoneText = document.getElementById('excel-dropzone-text');
    erroresPanel = document.getElementById('excel-errores-panel');
    erroresCount = document.getElementById('excel-errores-count');
    erroresLista = document.getElementById('excel-errores-lista');

    // Refs al modal compartido
    modalTitle   = document.getElementById('modal-bio-title');
    modalHeading = document.getElementById('modal-bio-heading');
    modalDetail  = document.getElementById('modal-bio-detail');
    modalVerLink = document.getElementById('modal-bio-ver');
    animSuccess  = document.getElementById('anim-success');
    animError    = document.getElementById('anim-error');

    // Actualizar dropzone-text al seleccionar archivo
    if (inputArchivo) {
      inputArchivo.addEventListener('change', () => {
        const f = inputArchivo.files?.[0];
        if (f && dropzoneText) dropzoneText.textContent = `📊 ${f.name} (${(f.size / 1024).toFixed(1)} KB)`;
      });
    }

    btnImportar.addEventListener('click', handleImportar);
  }

  return { init };
})();

// Inicializar ImportPersonalUI junto con el resto del DOM
document.addEventListener('DOMContentLoaded', () => {
  ImportPersonalUI.init();
});

/* ──────────────────────────────────────────────
   EXPORTAR REPORTE (PDF / EXCEL)
   ────────────────────────────────────────────── */
function exportarReporte(tipo) {
  const form = document.querySelector('form[action*="/asistencias"]');
  if (!form) return;
  const params = new URLSearchParams(new FormData(form));
  const url = `/asistencias/exportar/${tipo}?${params.toString()}`;
  window.location.href = url;
}
