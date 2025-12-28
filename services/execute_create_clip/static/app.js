// Form submission handler
document.getElementById('createClipForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const submitBtn = document.getElementById('submitBtn');
    const btnText = submitBtn.querySelector('.btn-text');
    const btnLoader = submitBtn.querySelector('.btn-loader');
    const statusMessage = document.getElementById('statusMessage');
    const jobStatus = document.getElementById('jobStatus');
    
    // Disable form and show loading state
    submitBtn.disabled = true;
    btnText.style.display = 'none';
    btnLoader.style.display = 'inline';
    statusMessage.style.display = 'none';
    jobStatus.style.display = 'none';
    
    // Get form data
    const formData = {
        business_name: document.getElementById('businessName').value,
        business_description: document.getElementById('businessDescription').value,
        business_type: document.getElementById('businessType').value || null,
        target_audience: document.getElementById('targetAudience').value || null,
        video_aims: document.getElementById('videoAims').value,
        email: document.getElementById('email').value
    };
    
    try {
        // Submit the request
        const response = await fetch('/api/create-clip', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(formData)
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to create video clip');
        }
        
        const result = await response.json();
        
        // Show success message
        showStatusMessage('success', `Job created successfully! Job ID: ${result.job_id}`);
        
        // Start polling for job status
        pollJobStatus(result.job_id);
        
    } catch (error) {
        showStatusMessage('error', `Error: ${error.message}`);
        submitBtn.disabled = false;
        btnText.style.display = 'inline';
        btnLoader.style.display = 'none';
    }
});

function showStatusMessage(type, message) {
    const statusMessage = document.getElementById('statusMessage');
    statusMessage.className = `status-message ${type}`;
    statusMessage.textContent = message;
    statusMessage.style.display = 'block';
}

function updateJobStatus(job) {
    const jobStatus = document.getElementById('jobStatus');
    const jobId = document.getElementById('jobId');
    const jobStatusText = document.getElementById('jobStatusText');
    const jobMessage = document.getElementById('jobMessage');
    
    jobId.textContent = job.job_id;
    jobStatusText.textContent = job.status;
    jobStatusText.className = job.status;
    jobMessage.textContent = job.message || 'No message';
    
    jobStatus.style.display = 'block';
}

let pollInterval = null;

function pollJobStatus(jobId) {
    // Clear any existing interval
    if (pollInterval) {
        clearInterval(pollInterval);
    }
    
    // Poll immediately
    checkJobStatus(jobId);
    
    // Then poll every 3 seconds
    pollInterval = setInterval(() => {
        checkJobStatus(jobId);
    }, 3000);
}

async function checkJobStatus(jobId) {
    try {
        const response = await fetch(`/api/status/${jobId}`);
        
        if (!response.ok) {
            throw new Error('Failed to check job status');
        }
        
        const job = await response.json();
        updateJobStatus(job);
        
        // Stop polling if job is completed or failed
        if (job.status === 'completed' || job.status === 'failed') {
            if (pollInterval) {
                clearInterval(pollInterval);
                pollInterval = null;
            }
            
            // Re-enable form
            const submitBtn = document.getElementById('submitBtn');
            const btnText = submitBtn.querySelector('.btn-text');
            const btnLoader = submitBtn.querySelector('.btn-loader');
            submitBtn.disabled = false;
            btnText.style.display = 'inline';
            btnLoader.style.display = 'none';
            
            // Show final status message
            if (job.status === 'completed') {
                showStatusMessage('success', 
                    `Video creation completed! Check your email (${job.email || 'provided email'}) for the video.`);
            } else {
                showStatusMessage('error', `Video creation failed: ${job.message || 'Unknown error'}`);
            }
        }
    } catch (error) {
        console.error('Error checking job status:', error);
        // Don't stop polling on error, just log it
    }
}

