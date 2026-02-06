// Main JavaScript for Expense Tracker
document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Auto-hide alerts after 5 seconds
    setTimeout(function() {
        var alerts = document.querySelectorAll('.alert');
        alerts.forEach(function(alert) {
            var bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Highlight active nav link
    const currentPath = window.location.pathname;
    document.querySelectorAll('.nav-link').forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
            link.setAttribute('aria-current', 'page');
        }
    });

    // Initialize any charts on the page
    if (document.getElementById('expenseChart')) {
        initExpenseChart();
    }

    if (document.getElementById('categoryChart')) {
        initCategoryChart();
    }

    // Initialize form validation
    if (document.querySelector('form')) {
        initFormValidation();
    }

    // Initialize file upload preview
    if (document.querySelector('.custom-file-input')) {
        initFileUploadPreview();
    }
});

// Format currency
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2
    }).format(amount);
}

// Initialize Expense Chart
function initExpenseChart() {
    const ctx = document.getElementById('expenseChart').getContext('2d');
    const chartData = JSON.parse(document.getElementById('expenseChart').dataset.chart);
    
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: chartData.labels,
            datasets: [{
                label: 'Expenses',
                data: chartData.data,
                backgroundColor: 'rgba(0, 150, 136, 0.2)',
                borderColor: 'rgba(0, 150, 136, 1)',
                borderWidth: 2,
                tension: 0.3,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return formatCurrency(context.raw);
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return formatCurrency(value);
                        }
                    }
                }
            }
        }
    });
}

// Initialize Category Chart
function initCategoryChart() {
    const ctx = document.getElementById('categoryChart').getContext('2d');
    const chartData = JSON.parse(document.getElementById('categoryChart').dataset.chart);
    
    // Generate colors for each category
    const backgroundColors = [
        'rgba(26, 35, 126, 0.8)',
        'rgba(0, 150, 136, 0.8)',
        'rgba(46, 204, 113, 0.8)',
        'rgba(230, 126, 34, 0.8)',
        'rgba(231, 76, 60, 0.8)',
        'rgba(142, 68, 173, 0.8)',
        'rgba(41, 128, 185, 0.8)',
        'rgba(44, 62, 80, 0.8)'
    ];

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: chartData.labels,
            datasets: [{
                data: chartData.data,
                backgroundColor: backgroundColors.slice(0, chartData.labels.length),
                borderWidth: 1,
                borderColor: '#fff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'right',
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const label = context.label || '';
                            const value = context.raw || 0;
                            const total = context.dataset.data.reduce((a, b) => a + b, 0);
                            const percentage = Math.round((value / total) * 100);
                            return `${label}: ${formatCurrency(value)} (${percentage}%)`;
                        }
                    }
                }
            },
            cutout: '70%'
        }
    });
}

// Form Validation
function initFormValidation() {
    // Fetch all the forms we want to apply custom Bootstrap validation styles to
    const forms = document.querySelectorAll('.needs-validation');

    // Loop over them and prevent submission
    Array.from(forms).forEach(form => {
        form.addEventListener('submit', event => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        }, false);
    });

    // Add custom validation for password match
    const password = document.getElementById('id_password1');
    const confirmPassword = document.getElementById('id_password2');
    
    if (password && confirmPassword) {
        function validatePassword() {
            if (password.value !== confirmPassword.value) {
                confirmPassword.setCustomValidity("Passwords don't match");
            } else {
                confirmPassword.setCustomValidity('');
            }
        }

        password.onchange = validatePassword;
        confirmPassword.onkeyup = validatePassword;
    }

    // Add toggle password visibility
    const togglePassword = document.querySelector('.toggle-password');
    if (togglePassword) {
        togglePassword.addEventListener('click', function() {
            const passwordInput = document.querySelector(this.getAttribute('toggle'));
            const type = passwordInput.getAttribute('type') === 'password' ? 'text' : 'password';
            passwordInput.setAttribute('type', type);
            this.classList.toggle('fa-eye');
            this.classList.toggle('fa-eye-slash');
        });
    }
}

// File Upload Preview
function initFileUploadPreview() {
    const fileInputs = document.querySelectorAll('.custom-file-input');
    
    fileInputs.forEach(input => {
        input.addEventListener('change', function(e) {
            const fileName = this.files[0] ? this.files[0].name : 'Choose file';
            const label = this.nextElementSibling;
            label.textContent = fileName;
            
            // Show image preview if it's an image
            if (this.files && this.files[0] && this.files[0].type.match('image.*')) {
                const preview = document.getElementById('imagePreview');
                if (preview) {
                    const reader = new FileReader();
                    
                    reader.onload = function(e) {
                        preview.innerHTML = `
                            <img src="${e.target.result}" class="img-thumbnail" alt="Preview" style="max-height: 200px;">
                            <button type="button" class="btn btn-sm btn-danger mt-2" id="removeImage">
                                <i class="fas fa-trash me-1"></i> Remove
                            </button>
                        `;
                        
                        // Add event listener to remove button
                        document.getElementById('removeImage').addEventListener('click', function() {
                            input.value = '';
                            label.textContent = 'Choose file';
                            preview.innerHTML = '';
                        });
                    }
                    
                    reader.readAsDataURL(this.files[0]);
                }
            }
        });
    });
}

// Animate numbers
function animateValue(obj, start, end, duration) {
    let startTimestamp = null;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        obj.innerHTML = formatCurrency(Math.floor(progress * (end - start) + start));
        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    };
    window.requestAnimationFrame(step);
}

// Initialize number animation on dashboard
function initNumberAnimation() {
    document.querySelectorAll('.counter').forEach(counter => {
        const target = +counter.getAttribute('data-target');
        animateValue(counter, 0, target, 2000);
    });
}

// Initialize datepicker if it exists
if (document.getElementById('id_date')) {
    const dateInput = document.getElementById('id_date');
    if (!dateInput.value) {
        const today = new Date();
        dateInput.value = today.toISOString().split('T')[0];
    }
}
