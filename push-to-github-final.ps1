# Final GitHub Push Script
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "GitHub Repository Push" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$repoOwner = "swayampatwa-dev"
$repoName = "Phonepay_toss"
$repoFullName = "$repoOwner/$repoName"

# Check if GitHub CLI is installed
$ghInstalled = Get-Command gh -ErrorAction SilentlyContinue

if ($ghInstalled) {
    Write-Host "[1/6] Checking GitHub CLI authentication..." -ForegroundColor Yellow
    $authStatus = gh auth status 2>&1
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] GitHub CLI is authenticated" -ForegroundColor Green
        Write-Host ""
        
        Write-Host "[2/6] Checking if repository exists..." -ForegroundColor Yellow
        $repoCheck = gh repo view $repoFullName 2>&1
        
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[INFO] Repository doesn't exist. Creating it..." -ForegroundColor Yellow
            Write-Host "Creating: $repoFullName" -ForegroundColor Green
            
            gh repo create $repoFullName --public --source=. --remote=origin --push 2>&1
            
            if ($LASTEXITCODE -eq 0) {
                Write-Host ""
                Write-Host "========================================" -ForegroundColor Green
                Write-Host "SUCCESS: Repository created and pushed!" -ForegroundColor Green
                Write-Host "Repository: https://github.com/$repoFullName" -ForegroundColor Green
                Write-Host "========================================" -ForegroundColor Green
                exit 0
            } else {
                Write-Host "[ERROR] Failed to create repository" -ForegroundColor Red
            }
        } else {
            Write-Host "[OK] Repository exists. Pushing changes..." -ForegroundColor Green
            Write-Host ""
            
            Write-Host "[3/6] Staging all changes..." -ForegroundColor Yellow
            git add -A
            
            Write-Host "[4/6] Committing changes..." -ForegroundColor Yellow
            git commit -m "feat: Add role selection for users with multiple roles (SPOC and MANAGER)

- Updated backend to filter users by email and role
- Added role selection modal for Google Sign-In and OTP login
- Modified User model to allow same email with different roles
- Updated GoogleAuthService and AuthService to check multiple roles
- Added RoleSelectionModal component for role selection UI
- Updated LoginController and OtpController to handle role selection
- Improved error handling and logging" 2>&1
            
            Write-Host "[5/6] Setting branch to main..." -ForegroundColor Yellow
            git branch -M main 2>&1
            
            Write-Host "[6/6] Pushing to GitHub..." -ForegroundColor Yellow
            git push -u origin main 2>&1
            
            if ($LASTEXITCODE -eq 0) {
                Write-Host ""
                Write-Host "========================================" -ForegroundColor Green
                Write-Host "SUCCESS: Changes pushed to GitHub!" -ForegroundColor Green
                Write-Host "Repository: https://github.com/$repoFullName" -ForegroundColor Green
                Write-Host "========================================" -ForegroundColor Green
                exit 0
            }
        }
    } else {
        Write-Host "[WARNING] GitHub CLI not authenticated" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "To authenticate, run:" -ForegroundColor White
        Write-Host "  gh auth login" -ForegroundColor Cyan
        Write-Host ""
        Write-Host "Or create the repository manually:" -ForegroundColor White
        Write-Host "  1. Go to: https://github.com/new" -ForegroundColor Cyan
        Write-Host "  2. Owner: $repoOwner" -ForegroundColor Green
        Write-Host "  3. Name: $repoName" -ForegroundColor Green
        Write-Host "  4. DO NOT initialize with README/.gitignore/license" -ForegroundColor Yellow
        Write-Host "  5. Then run: git push -u origin main" -ForegroundColor Cyan
    }
} else {
    Write-Host "[INFO] GitHub CLI not installed" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Please create the repository manually:" -ForegroundColor White
    Write-Host "  1. Go to: https://github.com/new" -ForegroundColor Cyan
    Write-Host "  2. Owner: $repoOwner" -ForegroundColor Green
    Write-Host "  3. Name: $repoName" -ForegroundColor Green
    Write-Host "  4. DO NOT initialize with README/.gitignore/license" -ForegroundColor Yellow
    Write-Host "  5. Then run: git push -u origin main" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "Current git status:" -ForegroundColor Yellow
git status --short

Write-Host ""
Write-Host "Ready to push once repository exists!" -ForegroundColor Green



