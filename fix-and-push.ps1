# Fix Remote URL and Push Script
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Fixing Remote URL and Pushing" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$repoOwner = "swayampatwa-dev"
$repoName = "Phonepay_toss"
$repoUrl = "https://github.com/$repoOwner/$repoName.git"

Write-Host "[1/7] Checking current remote configuration..." -ForegroundColor Yellow
git remote -v
Write-Host ""

Write-Host "[2/7] Removing existing remote..." -ForegroundColor Yellow
git remote remove origin 2>&1 | Out-Null
Write-Host "[OK] Remote removed" -ForegroundColor Green
Write-Host ""

Write-Host "[3/7] Adding correct remote URL..." -ForegroundColor Yellow
git remote add origin $repoUrl
Write-Host "[OK] Remote added: $repoUrl" -ForegroundColor Green
Write-Host ""

Write-Host "[4/7] Verifying remote..." -ForegroundColor Yellow
git remote -v
Write-Host ""

Write-Host "[5/7] Testing repository access..." -ForegroundColor Yellow
$testConnection = git ls-remote --heads origin 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "[OK] Repository is accessible" -ForegroundColor Green
} else {
    Write-Host "[WARNING] Cannot access repository. Checking authentication..." -ForegroundColor Yellow
    Write-Host $testConnection -ForegroundColor Red
    
    Write-Host ""
    Write-Host "Trying GitHub CLI authentication check..." -ForegroundColor Yellow
    $ghAuth = gh auth status 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] GitHub CLI not authenticated" -ForegroundColor Red
        Write-Host "Please run: gh auth login" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "[OK] GitHub CLI is authenticated" -ForegroundColor Green
}
Write-Host ""

Write-Host "[6/7] Staging all changes..." -ForegroundColor Yellow
git add -A
$status = git status --short
if ($status) {
    Write-Host "Files to commit:" -ForegroundColor Cyan
    $status | ForEach-Object { Write-Host "  $_" -ForegroundColor White }
} else {
    Write-Host "[INFO] No new changes to commit" -ForegroundColor Yellow
}
Write-Host ""

Write-Host "[7/7] Committing and pushing..." -ForegroundColor Yellow
git commit -m "feat: Add role selection for users with multiple roles (SPOC and MANAGER)

- Updated backend to filter users by email and role
- Added role selection modal for Google Sign-In and OTP login
- Modified User model to allow same email with different roles
- Updated GoogleAuthService and AuthService to check multiple roles
- Added RoleSelectionModal component for role selection UI
- Updated LoginController and OtpController to handle role selection
- Improved error handling and logging" 2>&1

git branch -M main 2>&1 | Out-Null

Write-Host "Pushing to origin main..." -ForegroundColor Yellow
git push -u origin main 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "SUCCESS: Code pushed to GitHub!" -ForegroundColor Green
    Write-Host "Repository: https://github.com/$repoOwner/$repoName" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "ERROR: Push failed" -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
    Write-Host ""
    Write-Host "Possible solutions:" -ForegroundColor Yellow
    Write-Host "1. Authenticate with GitHub CLI: gh auth login" -ForegroundColor White
    Write-Host "2. Check repository permissions" -ForegroundColor White
    Write-Host "3. Verify repository exists: gh repo view $repoOwner/$repoName" -ForegroundColor White
    Write-Host "4. Try SSH instead: git remote set-url origin git@github.com:$repoOwner/$repoName.git" -ForegroundColor White
}



