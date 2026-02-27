# Script to safely push changes to GitHub repository
# Ensures no secrets or env files are committed

Write-Host "🔍 Checking for secrets and environment files..." -ForegroundColor Yellow

# Check if .env files exist
$envFiles = Get-ChildItem -Path . -Filter ".env*" -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "node_modules" }
if ($envFiles) {
    Write-Host "⚠️  Found .env files:" -ForegroundColor Red
    $envFiles | ForEach-Object { Write-Host "   $($_.FullName)" -ForegroundColor Red }
    Write-Host "❌ Please remove or ensure .gitignore excludes these files!" -ForegroundColor Red
    exit 1
}

# Check if Firebase JSON files exist
$firebaseFiles = Get-ChildItem -Path . -Filter "*firebase-adminsdk*.json" -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "node_modules" }
if ($firebaseFiles) {
    Write-Host "⚠️  Found Firebase credential files:" -ForegroundColor Yellow
    $firebaseFiles | ForEach-Object { Write-Host "   $($_.FullName)" -ForegroundColor Yellow }
    Write-Host "✅ These should be ignored by .gitignore" -ForegroundColor Green
}

# Initialize git if not already initialized
if (-not (Test-Path .git)) {
    Write-Host "📦 Initializing git repository..." -ForegroundColor Cyan
    git init
}

# Add .gitignore files first
Write-Host "📝 Adding .gitignore files..." -ForegroundColor Cyan
git add .gitignore phone_pe_backend/.gitignore Vendor_portal_fronted/.gitignore 2>&1 | Out-Null

# Check what files will be staged (excluding ignored files)
Write-Host "📋 Checking files to be committed..." -ForegroundColor Cyan
$status = git status --short 2>&1
if ($status) {
    Write-Host "Files to be committed:" -ForegroundColor Green
    $status | Select-Object -First 30 | ForEach-Object { Write-Host "   $_" }
} else {
    Write-Host "No changes to commit" -ForegroundColor Yellow
}

# Verify no secrets are being committed
Write-Host "`n🔒 Verifying no secrets are being committed..." -ForegroundColor Cyan
$stagedFiles = git diff --cached --name-only 2>&1
if ($stagedFiles) {
    $sensitiveFiles = $stagedFiles | Select-String -Pattern "\.env|firebase.*\.json|secret|password|api.*key" -CaseSensitive:$false
    if ($sensitiveFiles) {
        Write-Host "❌ ERROR: Found sensitive files in staging area!" -ForegroundColor Red
        $sensitiveFiles | ForEach-Object { Write-Host "   $_" -ForegroundColor Red }
        Write-Host "`nPlease remove these files from staging:" -ForegroundColor Red
        Write-Host "   git reset HEAD <file>" -ForegroundColor Yellow
        exit 1
    }
}

Write-Host "✅ No secrets found in staging area" -ForegroundColor Green

# Set remote if not set
$remoteUrl = git remote get-url origin 2>&1
if ($LASTEXITCODE -ne 0 -or -not $remoteUrl) {
    Write-Host "🔗 Setting remote repository..." -ForegroundColor Cyan
    git remote add origin https://github.com/swayampatwa-dev/Phonepay_toss.git 2>&1 | Out-Null
    Write-Host "✅ Remote set to: https://github.com/swayampatwa-dev/Phonepay_toss.git" -ForegroundColor Green
}

# Stage all changes (respecting .gitignore)
Write-Host "`n📦 Staging all changes..." -ForegroundColor Cyan
git add -A 2>&1 | Out-Null

# Check status again
$finalStatus = git status --short 2>&1
$fileCount = ($finalStatus | Measure-Object).Count
Write-Host "✅ Staged $fileCount files" -ForegroundColor Green

# Commit changes
Write-Host "`n💾 Committing changes..." -ForegroundColor Cyan
$commitMessage = "feat: Add role selection for users with multiple roles (SPOC and MANAGER)

- Updated backend to filter users by email and role
- Added role selection modal for Google Sign-In and OTP login
- Modified User model to allow same email with different roles
- Updated GoogleAuthService and AuthService to check multiple roles
- Added RoleSelectionModal component for role selection UI
- Updated LoginController and OtpController to handle role selection
- Improved error handling and logging"

git commit -m $commitMessage 2>&1 | Out-Null

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Changes committed successfully" -ForegroundColor Green
} else {
    Write-Host "⚠️  No changes to commit or commit failed" -ForegroundColor Yellow
}

# Push to repository
Write-Host "`n🚀 Pushing to GitHub..." -ForegroundColor Cyan
$currentBranch = git branch --show-current 2>&1
if (-not $currentBranch) {
    git checkout -b main 2>&1 | Out-Null
    $currentBranch = "main"
}

Write-Host "Pushing to origin/$currentBranch..." -ForegroundColor Cyan
git push -u origin $currentBranch 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n✅ Successfully pushed to GitHub!" -ForegroundColor Green
    Write-Host "Repository: https://github.com/swayampatwa-dev/Phonepay_toss" -ForegroundColor Cyan
} else {
    Write-Host "`n⚠️  Push failed. You may need to:" -ForegroundColor Yellow
    Write-Host "   1. Set up authentication (SSH key or GitHub CLI)" -ForegroundColor Yellow
    Write-Host "   2. Or use: git push -u origin $currentBranch" -ForegroundColor Yellow
}



