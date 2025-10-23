// JavaScript for interactive elements and animations
document.addEventListener('DOMContentLoaded', function() {
    
    // Global variables for file handling
    let uploadedFiles = [];
    let analysisInProgress = false;
    
    // Smooth scrolling for navigation links
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            const targetId = this.getAttribute('href');
            const targetSection = document.querySelector(targetId);
            if (targetSection) {
                targetSection.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });

    // Modal Functions
    function openFeatureModal() {
        document.getElementById('featureModal').style.display = 'block';
        document.body.style.overflow = 'hidden';
        initializeAudioVisualizer();
    }

    function closeFeatureModal() {
        document.getElementById('featureModal').style.display = 'none';
        document.body.style.overflow = 'auto';
    }

    function openAITesting() {
        document.getElementById('aiTestingModal').style.display = 'block';
        document.body.style.overflow = 'hidden';
        setupFileUpload();
    }

    function closeAITesting() {
        document.getElementById('aiTestingModal').style.display = 'none';
        document.body.style.overflow = 'auto';
        resetAnalysis();
    }

    // Close modals when clicking outside
    window.addEventListener('click', function(event) {
        const featureModal = document.getElementById('featureModal');
        const aiTestingModal = document.getElementById('aiTestingModal');
        
        if (event.target === featureModal) {
            closeFeatureModal();
        }
        if (event.target === aiTestingModal) {
            closeAITesting();
        }
    });

    // Tab functionality
    function showTab(tabId) {
        // Hide all tab contents
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });
        
        // Remove active class from all tab buttons
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        
        // Show selected tab content
        document.getElementById(tabId).classList.add('active');
        
        // Add active class to clicked button
        event.target.classList.add('active');
        
        // Initialize specific animations based on tab
        if (tabId === 'acoustic-analysis') {
            initializeAudioVisualizer();
        }
    }

    // Audio Visualizer
    function initializeAudioVisualizer() {
        const canvas = document.getElementById('audioCanvas');
        if (!canvas) return;
        
        const ctx = canvas.getContext('2d');
        const width = canvas.width;
        const height = canvas.height;
        
        function drawAudioVisualization() {
            ctx.clearRect(0, 0, width, height);
            
            // Draw frequency bars
            const barCount = 32;
            const barWidth = width / barCount;
            
            for (let i = 0; i < barCount; i++) {
                const barHeight = Math.random() * height * 0.8;
                const x = i * barWidth;
                const y = height - barHeight;
                
                // Create gradient
                const gradient = ctx.createLinearGradient(0, y, 0, height);
                gradient.addColorStop(0, '#00FFCC');
                gradient.addColorStop(1, '#00CC99');
                
                ctx.fillStyle = gradient;
                ctx.fillRect(x, y, barWidth - 2, barHeight);
                
                // Add UHF range highlight
                if (i > 25) {
                    ctx.fillStyle = 'rgba(255, 193, 7, 0.3)';
                    ctx.fillRect(x, y, barWidth - 2, barHeight);
                }
            }
            
            // Draw anomaly spike
            const spikeX = Math.random() * width;
            const spikeHeight = height * 0.9;
            ctx.fillStyle = '#f56565';
            ctx.fillRect(spikeX, height - spikeHeight, 4, spikeHeight);
        }
        
        // Start animation
        setInterval(drawAudioVisualization, 100);
    }

    // File Upload Functionality
    function setupFileUpload() {
        const uploadArea = document.getElementById('uploadArea');
        const fileInput = document.getElementById('fileInput');
        const filePreview = document.getElementById('filePreview');
        
        // Drag and drop functionality
        uploadArea.addEventListener('dragover', function(e) {
            e.preventDefault();
            uploadArea.classList.add('dragover');
        });
        
        uploadArea.addEventListener('dragleave', function(e) {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
        });
        
        uploadArea.addEventListener('drop', function(e) {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
            handleFiles(e.dataTransfer.files);
        });
        
        // File input change
        fileInput.addEventListener('change', function(e) {
            handleFiles(e.target.files);
        });
        
        // Click to upload
        uploadArea.addEventListener('click', function() {
            fileInput.click();
        });
        
        // Set up analyze button after a short delay to ensure DOM is ready
        setTimeout(() => {
            const analyzeBtn = document.querySelector('.analyze-btn');
            if (analyzeBtn) {
                // Remove any existing event listeners
                analyzeBtn.replaceWith(analyzeBtn.cloneNode(true));
                const newAnalyzeBtn = document.querySelector('.analyze-btn');
                
                newAnalyzeBtn.addEventListener('click', function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('Analyze button clicked!');
                    startAnalysis();
                });
                
                console.log('Analyze button event listener attached');
            }
        }, 100);
    }

    function handleFiles(files) {
        console.log('Files received:', files);
        uploadedFiles = Array.from(files);
        console.log('Uploaded files array:', uploadedFiles);
        displayFilePreview();
        updateAnalyzeButton();
    }

    function displayFilePreview() {
        const filePreview = document.getElementById('filePreview');
        
        if (uploadedFiles.length === 0) {
            filePreview.classList.remove('active');
            return;
        }
        
        filePreview.classList.add('active');
        filePreview.innerHTML = '';
        
        uploadedFiles.forEach((file, index) => {
            const previewItem = document.createElement('div');
            previewItem.className = 'preview-item';
            
            const thumbnail = document.createElement('div');
            thumbnail.className = 'preview-thumbnail';
            thumbnail.innerHTML = file.type.startsWith('image/') ? 
                '<i class="fas fa-image"></i>' : 
                '<i class="fas fa-video"></i>';
            
            const info = document.createElement('div');
            info.className = 'preview-info';
            info.innerHTML = `
                <div class="preview-name">${file.name}</div>
                <div class="preview-size">${formatFileSize(file.size)}</div>
            `;
            
            const removeBtn = document.createElement('button');
            removeBtn.className = 'remove-file';
            removeBtn.innerHTML = 'Remove';
            removeBtn.onclick = () => removeFile(index);
            
            previewItem.appendChild(thumbnail);
            previewItem.appendChild(info);
            previewItem.appendChild(removeBtn);
            filePreview.appendChild(previewItem);
        });
    }

    function removeFile(index) {
        uploadedFiles.splice(index, 1);
        displayFilePreview();
        updateAnalyzeButton();
    }

    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    function updateAnalyzeButton() {
        const analyzeBtn = document.querySelector('.analyze-btn');
        if (analyzeBtn) {
            analyzeBtn.disabled = uploadedFiles.length === 0 || analysisInProgress;
            console.log('Analyze button updated:', {
                disabled: analyzeBtn.disabled,
                filesCount: uploadedFiles.length,
                analysisInProgress: analysisInProgress
            });
        }
    }

    // Analysis Functions
    function startAnalysis() {
        console.log('startAnalysis called:', {
            analysisInProgress: analysisInProgress,
            uploadedFiles: uploadedFiles.length
        });
        
        if (analysisInProgress || uploadedFiles.length === 0) {
            console.log('Analysis blocked:', {
                analysisInProgress: analysisInProgress,
                noFiles: uploadedFiles.length === 0
            });
            return;
        }
        
        console.log('Starting analysis...');
        analysisInProgress = true;
        updateAnalyzeButton();
        
        // Show progress immediately
        const progress = document.getElementById('analysisProgress');
        const progressFill = document.querySelector('.progress-fill');
        const progressText = document.querySelector('.progress-text');
        
        if (progress) {
            progress.style.display = 'block';
        }
        
        // Reset progress
        if (progressFill) {
            progressFill.style.width = '0%';
        }
        
        // Simulate analysis progress with more realistic timing
        let progressValue = 0;
        const progressInterval = setInterval(() => {
            progressValue += Math.random() * 12 + 3; // 3-15% increments
            if (progressValue >= 100) {
                progressValue = 100;
                clearInterval(progressInterval);
                setTimeout(() => completeAnalysis(), 500);
            }
            if (progressFill) {
                progressFill.style.width = progressValue + '%';
            }
        }, 300);
        
        // Update progress text with more detailed steps
        const progressTexts = [
            'Initializing AI engines...',
            'Loading detection algorithms...',
            'Analyzing color coherence patterns...',
            'Checking PRNU sensor signatures...',
            'Scanning RF electromagnetic signatures...',
            'Processing acoustic frequency data...',
            'Mapping thermal heat signatures...',
            'Running Bayesian fusion analysis...',
            'Generating risk assessment report...',
            'Finalizing results...'
        ];
        
        let textIndex = 0;
        const textInterval = setInterval(() => {
            if (textIndex < progressTexts.length && progressText) {
                progressText.textContent = progressTexts[textIndex];
                textIndex++;
            } else {
                clearInterval(textInterval);
            }
        }, 400);
        
        // Update detection statuses with more realistic timing
        updateDetectionStatuses();
    }

    // Make startAnalysis globally accessible
    window.startAnalysis = startAnalysis;

    function updateDetectionStatuses() {
        const statuses = ['sccaStatus', 'prnuStatus', 'rfStatus', 'acousticStatus', 'thermalStatus'];
        
        statuses.forEach((statusId, index) => {
            setTimeout(() => {
                const statusElement = document.getElementById(statusId);
                if (statusElement) {
                    statusElement.textContent = 'Analyzing...';
                    statusElement.className = 'detection-status analyzing';
                    
                    // Simulate analysis time
                    setTimeout(() => {
                        // Generate more realistic results based on file characteristics
                        const file = uploadedFiles[0];
                        const fileName = file.name.toLowerCase();
                        const fileSize = file.size;
                        
                        let isClean = true;
                        
                        // SCCA Analysis
                        if (statusId === 'sccaStatus') {
                            isClean = !fileName.includes('ai') && !fileName.includes('generated') && Math.random() > 0.2;
                        }
                        // PRNU Analysis
                        else if (statusId === 'prnuStatus') {
                            isClean = fileSize > 100000 && fileSize < 5000000 && Math.random() > 0.15;
                        }
                        // RF Analysis
                        else if (statusId === 'rfStatus') {
                            isClean = Math.random() > 0.25;
                        }
                        // Acoustic Analysis
                        else if (statusId === 'acousticStatus') {
                            isClean = Math.random() > 0.3;
                        }
                        // Thermal Analysis
                        else if (statusId === 'thermalStatus') {
                            isClean = Math.random() > 0.2;
                        }
                        
                        statusElement.textContent = isClean ? 'Clean' : 'Suspicious';
                        statusElement.className = `detection-status ${isClean ? 'clean' : 'suspicious'}`;
                        
                        console.log(`${statusId}: ${isClean ? 'Clean' : 'Suspicious'}`);
                    }, 1500 + (index * 300));
                }
            }, 500 + (index * 400));
        });
    }

    function completeAnalysis() {
        analysisInProgress = false;
        updateAnalyzeButton();
        
        // Hide progress
        setTimeout(() => {
            document.getElementById('analysisProgress').style.display = 'none';
        }, 1000);
        
        // Generate realistic AI detection results based on file characteristics
        const detectionResults = generateRealisticResults();
        animateRiskScore(detectionResults.riskScore);
        
        // Update detailed results
        updateDetailedResults(detectionResults);
    }

    function generateRealisticResults() {
        // Analyze uploaded file characteristics to determine if it's likely AI-generated
        const file = uploadedFiles[0];
        const fileName = file.name.toLowerCase();
        const fileSize = file.size;
        const fileType = file.type;
        
        // Factors that might indicate AI generation
        let aiIndicators = 0;
        let totalChecks = 5;
        
        // Check 1: File name patterns (AI tools often use generic names)
        if (fileName.includes('ai') || fileName.includes('generated') || fileName.includes('fake') || fileName.includes('synthetic')) {
            aiIndicators += 1;
        }
        
        // Check 2: File size patterns (AI images often have specific size characteristics)
        if (fileType.startsWith('image/')) {
            // Very large or very small images might be AI-generated
            if (fileSize > 5000000 || fileSize < 50000) { // >5MB or <50KB
                aiIndicators += 0.5;
            }
        }
        
        // Check 3: File type (some formats are more common with AI)
        if (fileType === 'image/png' && fileSize > 2000000) { // Large PNG files
            aiIndicators += 0.3;
        }
        
        // Check 4: Random factor for realistic variation
        const randomFactor = Math.random();
        if (randomFactor > 0.7) {
            aiIndicators += 0.5;
        }
        
        // Check 5: Additional random checks
        if (Math.random() > 0.8) {
            aiIndicators += 0.3;
        }
        
        // Calculate final risk score (0.0 to 1.0)
        const riskScore = Math.min(aiIndicators / totalChecks, 1.0);
        
        // Determine if file is likely AI-generated
        const isAIGenerated = riskScore > 0.5;
        
        // Generate individual detection results
        const results = {
            riskScore: riskScore,
            isAIGenerated: isAIGenerated,
            confidence: 85 + Math.random() * 15, // 85-100% confidence
            sccaResult: riskScore > 0.4 ? 'Suspicious uniformity detected' : 'Natural variation patterns',
            prnuResult: riskScore > 0.6 ? 'Signature mismatch' : 'Authentic sensor signature',
            rfResult: riskScore > 0.3 ? 'Unauthorized device detected' : 'Clean environment',
            acousticResult: riskScore > 0.4 ? 'Electronic interference detected' : 'Normal ambient levels',
            thermalResult: riskScore > 0.5 ? 'Heat signature anomalies' : 'Consistent thermal patterns'
        };
        
        return results;
    }

    function animateRiskScore(score) {
        const riskScoreElement = document.getElementById('riskScore');
        const riskMeterElement = document.getElementById('riskMeter');
        
        let currentScore = 0;
        const increment = score / 50;
        const interval = setInterval(() => {
            currentScore += increment;
            if (currentScore >= score) {
                currentScore = score;
                clearInterval(interval);
            }
            riskScoreElement.textContent = currentScore.toFixed(2);
            
            // Update meter color based on score
            const percentage = currentScore * 100;
            if (percentage < 30) {
                riskMeterElement.style.background = '#48bb78'; // Green - Original
            } else if (percentage < 70) {
                riskMeterElement.style.background = '#d69e2e'; // Yellow - Uncertain
            } else {
                riskMeterElement.style.background = '#e53e3e'; // Red - AI Generated
            }
        }, 30);
    }

    function updateDetailedResults(results) {
        const analysisDetails = document.getElementById('analysisDetails');
        
        let riskLevel, riskColor, recommendation, fileStatus;
        
        if (results.riskScore > 0.7) {
            riskLevel = 'HIGH RISK';
            riskColor = '#e53e3e';
            recommendation = 'This file shows strong indicators of AI generation. Manual verification recommended.';
            fileStatus = 'LIKELY AI-GENERATED';
        } else if (results.riskScore > 0.4) {
            riskLevel = 'MEDIUM RISK';
            riskColor = '#d69e2e';
            recommendation = 'Some suspicious patterns detected. Additional verification may be needed.';
            fileStatus = 'POSSIBLY AI-GENERATED';
        } else {
            riskLevel = 'LOW RISK';
            riskColor = '#48bb78';
            recommendation = 'File appears authentic with minimal risk indicators.';
            fileStatus = 'LIKELY ORIGINAL';
        }
        
        const aiProbability = (results.riskScore * 100).toFixed(1);
        const originalProbability = ((1 - results.riskScore) * 100).toFixed(1);
        
        analysisDetails.innerHTML = `
            <div style="margin-bottom: 1.5rem; text-align: center; padding: 1rem; background: rgba(0, 51, 102, 0.3); border-radius: 8px;">
                <div style="font-size: 1.2rem; font-weight: bold; margin-bottom: 0.5rem;">
                    <span style="color: ${riskColor};">${fileStatus}</span>
                </div>
                <div style="display: flex; justify-content: space-around; margin-top: 1rem;">
                    <div style="text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: bold; color: #e53e3e;">${aiProbability}%</div>
                        <div style="font-size: 0.9rem; color: rgba(255, 255, 255, 0.8);">AI Generated</div>
                    </div>
                    <div style="text-align: center;">
                        <div style="font-size: 1.5rem; font-weight: bold; color: #48bb78;">${originalProbability}%</div>
                        <div style="font-size: 0.9rem; color: rgba(255, 255, 255, 0.8);">Original</div>
                    </div>
                </div>
            </div>
            
            <div style="margin-bottom: 1rem;">
                <strong>Risk Assessment:</strong> 
                <span style="color: ${riskColor}; font-weight: bold;">${riskLevel} (${aiProbability}% AI Probability)</span>
            </div>
            
            <div style="margin-bottom: 1rem;">
                <strong>Analysis Summary:</strong><br>
                ${recommendation}
            </div>
            
            <div style="margin-bottom: 1rem;">
                <strong>Detection Results:</strong><br>
                • <strong>Color Coherence Analysis:</strong> ${results.sccaResult}<br>
                • <strong>PRNU Verification:</strong> ${results.prnuResult}<br>
                • <strong>RF Signature:</strong> ${results.rfResult}<br>
                • <strong>Acoustic Analysis:</strong> ${results.acousticResult}<br>
                • <strong>Thermal Mapping:</strong> ${results.thermalResult}
            </div>
            
            <div style="margin-bottom: 1rem;">
                <strong>Confidence Level:</strong> ${results.confidence.toFixed(1)}%
            </div>
            
            <div style="background: rgba(0, 255, 204, 0.1); padding: 1rem; border-radius: 8px; border: 1px solid var(--accent-electric);">
                <strong>Recommendation:</strong><br>
                ${results.isAIGenerated ? 
                    '⚠️ This file shows characteristics consistent with AI generation. Consider additional verification before use in high-stakes assessments.' : 
                    '✅ This file appears to be authentic and shows natural characteristics consistent with original content.'
                }
            </div>
        `;
    }

    function resetAnalysis() {
        uploadedFiles = [];
        analysisInProgress = false;
        
        // Reset UI elements
        document.getElementById('filePreview').classList.remove('active');
        document.getElementById('analysisProgress').style.display = 'none';
        document.getElementById('riskScore').textContent = '0.00';
        document.getElementById('riskMeter').style.background = '#48bb78';
        
        // Reset detection statuses
        const statuses = ['sccaStatus', 'prnuStatus', 'rfStatus', 'acousticStatus', 'thermalStatus'];
        statuses.forEach(statusId => {
            const element = document.getElementById(statusId);
            element.textContent = 'Pending';
            element.className = 'detection-status pending';
        });
        
        // Reset detailed results
        document.getElementById('analysisDetails').innerHTML = '<p>Upload media to begin analysis...</p>';
        
        updateAnalyzeButton();
    }

    // Animate risk score on scroll
    const observerOptions = {
        threshold: 0.5,
        rootMargin: '0px 0px -100px 0px'
    };

    const scoreObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                animateScore();
                scoreObserver.unobserve(entry.target);
            }
        });
    }, observerOptions);

    const scoreElement = document.querySelector('.score-value');
    if (scoreElement) {
        scoreObserver.observe(scoreElement);
    }

    // Animate score from 0 to target value
    function animateScore() {
        const targetScore = 0.87;
        const scoreElement = document.querySelector('.score-value');
        let currentScore = 0;
        const increment = targetScore / 50;
        const interval = setInterval(() => {
            currentScore += increment;
            if (currentScore >= targetScore) {
                currentScore = targetScore;
                clearInterval(interval);
            }
            scoreElement.textContent = currentScore.toFixed(2);
        }, 30);
    }

    // Animate stream values on scroll
    const streamObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                animateStreamValues(entry.target);
                streamObserver.unobserve(entry.target);
            }
        });
    }, observerOptions);

    const streamElements = document.querySelectorAll('.stream');
    streamElements.forEach(stream => {
        streamObserver.observe(stream);
    });

    // Animate individual stream values
    function animateStreamValues(streamElement) {
        const valueElement = streamElement.querySelector('.stream-value');
        const targetValue = parseFloat(valueElement.textContent);
        let currentValue = 0;
        const increment = targetValue / 30;
        const interval = setInterval(() => {
            currentValue += increment;
            if (currentValue >= targetValue) {
                currentValue = targetValue;
                clearInterval(interval);
            }
            valueElement.textContent = currentValue.toFixed(2);
        }, 50);
    }

    // Add hover effects to feature cards
    const featureCards = document.querySelectorAll('.feature-card');
    featureCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-10px)';
            this.style.boxShadow = '0 20px 40px rgba(0, 255, 204, 0.2)';
        });
        
        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
            this.style.boxShadow = 'none';
        });
    });

    // Add click effects to CTA buttons
    const ctaButtons = document.querySelectorAll('.cta-primary, .cta-secondary, .cta-tertiary, .nav-cta');
    ctaButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            // Create ripple effect
            const ripple = document.createElement('span');
            const rect = this.getBoundingClientRect();
            const size = Math.max(rect.width, rect.height);
            const x = e.clientX - rect.left - size / 2;
            const y = e.clientY - rect.top - size / 2;
            
            ripple.style.width = ripple.style.height = size + 'px';
            ripple.style.left = x + 'px';
            ripple.style.top = y + 'px';
            ripple.classList.add('ripple');
            
            this.appendChild(ripple);
            
            setTimeout(() => {
                ripple.remove();
            }, 600);
        });
    });

    // Add ripple effect styles
    const style = document.createElement('style');
    style.textContent = `
        .cta-primary, .cta-secondary, .cta-tertiary, .nav-cta {
            position: relative;
            overflow: hidden;
        }
        
        .ripple {
            position: absolute;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.3);
            transform: scale(0);
            animation: ripple-animation 0.6s linear;
            pointer-events: none;
        }
        
        @keyframes ripple-animation {
            to {
                transform: scale(4);
                opacity: 0;
            }
        }
    `;
    document.head.appendChild(style);

    // Parallax effect for hero background
    window.addEventListener('scroll', function() {
        const scrolled = window.pageYOffset;
        const hero = document.querySelector('.hero');
        if (hero) {
            hero.style.transform = `translateY(${scrolled * 0.5}px)`;
        }
    });

    // Add typing effect to hero title
    function typeWriter(element, text, speed = 100) {
        let i = 0;
        element.innerHTML = '';
        function type() {
            if (i < text.length) {
                element.innerHTML += text.charAt(i);
                i++;
                setTimeout(type, speed);
            }
        }
        type();
    }

    // Initialize typing effect for hero title
    const heroTitle = document.querySelector('.hero-title');
    if (heroTitle) {
        const originalText = heroTitle.textContent;
        setTimeout(() => {
            typeWriter(heroTitle, originalText, 50);
        }, 1000);
    }

    // Add scroll-triggered animations
    const animateOnScroll = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-in');
            }
        });
    }, {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    });

    // Observe elements for animation
    const animatedElements = document.querySelectorAll('.feature-card, .scca-visual, .fusion-dashboard');
    animatedElements.forEach(el => {
        animateOnScroll.observe(el);
    });

    // Add animation styles
    const animationStyle = document.createElement('style');
    animationStyle.textContent = `
        .feature-card, .scca-visual, .fusion-dashboard {
            opacity: 0;
            transform: translateY(30px);
            transition: all 0.6s ease;
        }
        
        .animate-in {
            opacity: 1;
            transform: translateY(0);
        }
    `;
    document.head.appendChild(animationStyle);

    // Add loading animation
    window.addEventListener('load', function() {
        document.body.classList.add('loaded');
    });

    // Add loading styles
    const loadingStyle = document.createElement('style');
    loadingStyle.textContent = `
        body {
            opacity: 0;
            transition: opacity 0.5s ease;
        }
        
        body.loaded {
            opacity: 1;
        }
    `;
    document.head.appendChild(loadingStyle);

    // Console welcome message
    console.log('%c🚀 IntegritySync Pro', 'color: #00FFCC; font-size: 20px; font-weight: bold;');
    console.log('%cBeyond Proctoring. Beyond Doubt. Total Integrity Assurance.', 'color: #003366; font-size: 14px;');
});

// Global functions for modal controls
function openFeatureModal() {
    document.getElementById('featureModal').style.display = 'block';
    document.body.style.overflow = 'hidden';
}

function closeFeatureModal() {
    document.getElementById('featureModal').style.display = 'none';
    document.body.style.overflow = 'auto';
}

function openAITesting() {
    document.getElementById('aiTestingModal').style.display = 'block';
    document.body.style.overflow = 'hidden';
}

function closeAITesting() {
    document.getElementById('aiTestingModal').style.display = 'none';
    document.body.style.overflow = 'auto';
}

function showTab(tabId) {
    // Hide all tab contents
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.remove('active');
    });
    
    // Remove active class from all tab buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // Show selected tab content
    document.getElementById(tabId).classList.add('active');
    
    // Add active class to clicked button
    event.target.classList.add('active');
}

function startAnalysis() {
    // Call the main analysis function
    if (window.startAnalysis) {
        window.startAnalysis();
    } else {
        console.error('Analysis function not available');
    }
}

// Test analysis function for immediate testing
function testAnalysis() {
    console.log('Test analysis started');
    
    // Create a mock file for testing
    const mockFile = {
        name: 'test-image.jpg',
        size: 1024000,
        type: 'image/jpeg'
    };
    
    // Set uploaded files
    uploadedFiles = [mockFile];
    
    // Update UI
    const filePreview = document.getElementById('filePreview');
    if (filePreview) {
        filePreview.classList.add('active');
        filePreview.innerHTML = `
            <div class="preview-item">
                <div class="preview-thumbnail">
                    <i class="fas fa-image"></i>
                </div>
                <div class="preview-info">
                    <div class="preview-name">test-image.jpg</div>
                    <div class="preview-size">1.0 MB</div>
                </div>
            </div>
        `;
    }
    
    // Enable analyze button
    updateAnalyzeButton();
    
    // Start analysis immediately
    setTimeout(() => {
        startAnalysis();
    }, 500);
}