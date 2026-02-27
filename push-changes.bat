@echo off
echo ========================================
echo Pushing changes to GitHub
echo ========================================
echo.

cd /d "%~dp0"

echo [1/6] Checking git status...
git status --short
echo.

echo [2/6] Verifying no secrets are being committed...
git ls-files | findstr /i "\.env firebase.*\.json" >nul
if %errorlevel% equ 0 (
    echo ERROR: Found sensitive files! Aborting.
    git ls-files | findstr /i "\.env firebase.*\.json"
    exit /b 1
)
echo OK: No sensitive files found
echo.

echo [3/6] Staging all changes...
git add -A
echo OK: Changes staged
echo.

echo [4/6] Committing changes...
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

echo [5/6] Setting branch to main...
git branch -M main
echo.

echo [6/6] Pushing to GitHub...
git push -u origin main
if %errorlevel% equ 0 (
    echo.
    echo ========================================
    echo SUCCESS: Changes pushed to GitHub!
    echo Repository: https://github.com/swayampatwa-dev/Phonepay_toss
    echo ========================================
) else (
    echo.
    echo ========================================
    echo ERROR: Push failed
    echo You may need to authenticate with GitHub
    echo ========================================
)
echo.

pause



