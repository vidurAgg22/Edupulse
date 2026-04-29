/**
 * edupulse.js  –  EduPulse shared JavaScript utilities
 * Loaded on every page via base.html.
 */

'use strict';

// ── Auto-dismiss alerts after 5 seconds ───────────────────────────────────
document.querySelectorAll('.alert.fade.show').forEach(el => {
  setTimeout(() => {
    const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
    bsAlert.close();
  }, 5000);
});

// ── Drag-and-drop file upload zone ────────────────────────────────────────
const uploadZone = document.querySelector('.upload-zone');
if (uploadZone) {
  const fileInput = document.querySelector('input[type="file"]');

  uploadZone.addEventListener('dragover', e => {
    e.preventDefault();
    uploadZone.classList.add('dragover');
  });
  uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragover'));
  uploadZone.addEventListener('drop', e => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    if (fileInput && e.dataTransfer.files.length) {
      fileInput.files = e.dataTransfer.files;
      uploadZone.querySelector('.upload-filename').textContent = e.dataTransfer.files[0].name;
    }
  });
  uploadZone.addEventListener('click', () => fileInput && fileInput.click());
  if (fileInput) {
    fileInput.addEventListener('change', () => {
      const fn = uploadZone.querySelector('.upload-filename');
      if (fn && fileInput.files.length) fn.textContent = fileInput.files[0].name;
    });
  }
}

// ── Confirm delete buttons ────────────────────────────────────────────────
// Any form with data-confirm will prompt before submit
document.querySelectorAll('form[data-confirm]').forEach(form => {
  form.addEventListener('submit', e => {
    if (!confirm(form.dataset.confirm)) e.preventDefault();
  });
});

// ── Active nav link highlight fallback ───────────────────────────────────
// Ensures correct sidebar link is highlighted even on edge-case URLs
(function() {
  const path = window.location.pathname;
  document.querySelectorAll('#sidebar .nav-link').forEach(link => {
    const href = link.getAttribute('href');
    if (href && href !== '/' && path.startsWith(href)) {
      link.classList.add('active');
    }
  });
})();
