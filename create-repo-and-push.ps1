# GitHub Repository Creation and Push Script
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "GitHub Repository Setup and Push" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if GitHub CLI is installed
$ghInstalled = Get-Command gh -ErrorAction SilentlyContinue

if ($ghInstalled) {
    Write-Host "[1/5] GitHub CLI found. Checking authentication..." -ForegroundColor Yellow
    $ghAuth = gh auth status 2>&1
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[2/5] Creating repository on GitHub..." -ForegroundColor Yellow
        Write-Host "Repository: swayampatwa-dev/Phonepay_toss" -ForegroundColor Green
        
        # Create repository
        gh repo create swayampatwa-dev/Phonepay_toss --public --source=. --remote=origin --push 2>&1
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host ""
            Write-Host "========================================" -ForegroundColor Green
            Write-Host "SUCCESS: Repository created and pushed!" -ForegroundColor Green
            Write-Host "Repository: https://github.com/swayampatwa-dev/Phonepay_toss" -ForegroundColor Green
            Write-Host "========================================" -ForegroundColor Green
            exit 0
        } else {
            Write-Host "[ERROR] Failed to create repository via GitHub CLI" -ForegroundColor Red
            Write-Host "You may need to create it manually on GitHub.com" -ForegroundColor Yellow
        }
    } else {
        Write-Host "[WARNING] GitHub CLI not authenticated" -ForegroundColor Yellow
        Write-Host "Run: gh auth login" -ForegroundColor Yellow
    }
} else {
    Write-Host "[INFO] GitHub CLI not found" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "[3/5] Checking git status..." -ForegroundColor Yellow
git status --short

Write-Host ""
Write-Host "[4/5] Verifying no secrets..." -ForegroundColor Yellow
$sensitiveFiles = git ls-files | Select-String -Pattern "\.env|firebase.*\.json" -CaseSensitive:$false
if ($sensitiveFiles) {
    Write-Host "[ERROR] Found sensitive files!" -ForegroundColor Red
    $sensitiveFiles | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
    exit 1
} else {
    Write-Host "[OK] No sensitive files found" -ForegroundColor Green
}

Write-Host ""
Write-Host "[5/5] Staging and committing..." -ForegroundColor Yellow
git add -A
git commit -m "feat: Add role selection for users with multiple roles (SPOC and MANAGER)

- Updated backend to filter users by email and role
- Added role selection modal for Google Sign-In and OTP login
- Modified User model to allow same email with different roles
- Updated GoogleAuthService and AuthService to check multiple roles
- Added RoleSelectionModal component for role selection UI
- Updated LoginController and OtpController to handle role selection
- Improved error handling and logging" 2>&1

git branch -M main 2>&1

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "MANUAL STEPS REQUIRED" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Create repository on GitHub:" -ForegroundColor White
Write-Host "   https://github.com/new" -ForegroundColor Cyan
Write-Host ""
Write-Host "2. Repository details:" -ForegroundColor White
Write-Host "   - Owner: swayampatwa-dev" -ForegroundColor Green
Write-Host "   - Name: Phonepay_toss" -ForegroundColor Green
Write-Host "   - DO NOT initialize with README/.gitignore/license" -ForegroundColor Yellow
Write-Host ""
Write-Host "3. After creating, run:" -ForegroundColor White
Write-Host "   git push -u origin main" -ForegroundColor Cyan
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan



