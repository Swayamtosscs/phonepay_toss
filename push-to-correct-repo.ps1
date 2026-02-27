# Push to Correct Repository
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Pushing to Correct Repository" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$repoUrl = "https://github.com/Swayamtosscs/phonepay_toss.git"

Write-Host "[1/5] Removing old remote..." -ForegroundColor Yellow
git remote remove origin 2>&1 | Out-Null
Write-Host "[OK] Old remote removed" -ForegroundColor Green
Write-Host ""

Write-Host "[2/5] Adding correct remote..." -ForegroundColor Yellow
git remote add origin $repoUrl
Write-Host "[OK] Remote added: $repoUrl" -ForegroundColor Green
Write-Host ""

Write-Host "[3/5] Verifying remote configuration..." -ForegroundColor Yellow
git remote -v
Write-Host ""

Write-Host "[4/5] Staging all changes..." -ForegroundColor Yellow
git add -A
$status = git status --short
if ($status) {
    Write-Host "Files staged:" -ForegroundColor Cyan
    $status | ForEach-Object { Write-Host "  $_" -ForegroundColor White }
} else {
    Write-Host "[INFO] No new changes" -ForegroundColor Yellow
}
Write-Host ""

Write-Host "[5/5] Committing and pushing..." -ForegroundColor Yellow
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
$pushOutput = git push -u origin main 2>&1
Write-Host $pushOutput

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "SUCCESS: Code pushed to GitHub!" -ForegroundColor Green
    Write-Host "Repository: https://github.com/Swayamtosscs/phonepay_toss" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "Push completed with warnings or errors" -ForegroundColor Yellow
    Write-Host "Check the output above for details" -ForegroundColor Yellow
    Write-Host "========================================" -ForegroundColor Red
}



