document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Handle button loading states
    document.querySelectorAll('a[data-loading-text]').forEach(button => {
        button.addEventListener('click', function(e) {
            // Only handle if it's not a dropdown toggle
            if (!this.classList.contains('dropdown-toggle')) {
                const originalText = this.innerHTML;
                this.innerHTML = this.getAttribute('data-loading-text');
                this.classList.add('btn-loading');
                
                // Revert after 2 seconds if still on the same page
                setTimeout(() => {
                    if (this.classList.contains('btn-loading')) {
                        this.innerHTML = originalText;
                        this.classList.remove('btn-loading');
                    }
                }, 2000);
            }
        });
    });

    // Handle form submissions with AJAX
    document.querySelectorAll('form:not([data-no-ajax])').forEach(form => {
        form.addEventListener('submit', function(e) {
            if (this.dataset.submitting || this.method.toLowerCase() === 'get') return;
            
            e.preventDefault();
            this.dataset.submitting = true;
            
            // Show loading state on submit buttons
            const submitButtons = this.querySelectorAll('button[type="submit"], input[type="submit"]');
            submitButtons.forEach(btn => {
                const originalContent = btn.innerHTML;
                btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span> Processing...';
                btn.disabled = true;
                btn.dataset.originalContent = originalContent;
            });
            
            const formData = new FormData(this);
            const url = this.action;
            const method = this.method;
            
            fetch(url, {
                method: method,
                body: formData,
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFTTOKEN': document.querySelector('[name=csrfmiddlewaretoken]').value
                },
                credentials: 'same-origin'
            })
            .then(response => {
                if (response.redirected) {
                    window.location.href = response.url;
                    return {};
                }
                return response.json().catch(() => ({}));
            })
            .then(data => {
                if (data.redirect) {
                    window.location.href = data.redirect;
                } else if (data.success) {
                    showAlert(data.message || 'Operation completed successfully!', 'success');
                    if (data.reload) {
                        setTimeout(() => window.location.reload(), 1500);
                    }
                } else if (data.error) {
                    throw new Error(data.error);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showAlert(error.message || 'An error occurred. Please try again.', 'danger');
            })
            .finally(() => {
                // Reset form buttons
                submitButtons.forEach(btn => {
                    if (btn.dataset.originalContent) {
                        btn.innerHTML = btn.dataset.originalContent;
                        delete btn.dataset.originalContent;
                    }
                    btn.disabled = false;
                });
                this.dataset.submitting = false;
            });
        });
    });

    // Show alert message
    function showAlert(message, type = 'info', permanent = false) {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.role = 'alert';
        alertDiv.innerHTML = `
            ${getAlertIcon(type)}
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
        `;
        
        const container = document.querySelector('.alerts-container') || document.body;
        container.prepend(alertDiv);
        
        if (!permanent) {
            setTimeout(() => {
                const bsAlert = new bootstrap.Alert(alertDiv);
                bsAlert.close();
            }, 5000);
        }
    }
    
    // Get appropriate icon for alert type
    function getAlertIcon(type) {
        const icons = {
            'success': 'check-circle',
            'danger': 'exclamation-triangle',
            'warning': 'exclamation-circle',
            'info': 'info-circle'
        };
        return `<i class="fas fa-${icons[type] || 'info-circle'} me-2"></i>`;
    }
    
    // Make functions available globally
    window.showAlert = showAlert;
    window.getAlertIcon = getAlertIcon;
});
