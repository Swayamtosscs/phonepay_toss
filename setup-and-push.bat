@echo off
echo ========================================
echo GitHub Repository Setup and Push
echo ========================================
echo.

cd /d "%~dp0"

echo [Step 1] Checking git status...
git status --short
echo.

echo [Step 2] Verifying no secrets are being committed...
git ls-files | findstr /i "\.env firebase.*\.json" >nul
if %errorlevel% equ 0 (
    echo ERROR: Found sensitive files! Aborting.
    git ls-files | findstr /i "\.env firebase.*\.json"
    exit /b 1
)
echo OK: No sensitive files found
echo.

echo [Step 3] Staging all changes...
git add -A
echo OK: Changes staged
echo.

echo [Step 4] Committing changes...
git commit -m "feat: Add role selection for users with multiple roles (SPOC and MANAGER)

- Updated backend to filter users by email and role
- Added role selection modal for Google Sign-In and OTP login
- Modified User model to allow same email with different roles
- Updated GoogleAuthService and AuthService to check multiple roles
- Added RoleSelectionModal component for role selection UI
- Updated LoginController and OtpController to handle role selection
- Improved error handling and logging"
if %errorlevel% neq 0 (
    echo WARNING: Commit failed or no changes to commit
)
echo.

echo [Step 5] Setting branch to main...
git branch -M main
echo.

echo [Step 6] Checking remote repository...
git remote -v
echo.

echo ========================================
echo IMPORTANT: Repository Setup Required
echo ========================================
echo.
echo The repository 'https://github.com/swayampatwa-dev/Phonepay_toss.git' doesn't exist yet.
echo.
echo Please do ONE of the following:
echo.
echo OPTION 1: Create the repository on GitHub first
echo   1. Go to: https://github.com/new
echo   2. Repository name: Phonepay_toss
echo   3. Owner: swayampatwa-dev
echo   4. Choose Public or Private
echo   5. DO NOT initialize with README, .gitignore, or license
echo   6. Click "Create repository"
echo   7. Then run this script again
echo.
echo OPTION 2: Use a different repository URL
echo   Run: git remote set-url origin YOUR_REPO_URL
echo   Then run this script again
echo.
echo OPTION 3: Push to existing repository
echo   If the repository exists, you may need to authenticate:
echo   - Use GitHub CLI: gh auth login
echo   - Or use SSH: git remote set-url origin git@github.com:swayampatwa-dev/Phonepay_toss.git
echo.
echo ========================================
echo.

pause



