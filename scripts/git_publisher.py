# Git Publisher for IoT Reports
"""
Handles Git operations: staging, committing, and pushing reports to GitHub.
"""

import os
import subprocess
from datetime import datetime
from typing import Optional, Tuple

class GitPublisher:
    def __init__(self, repo_path: Optional[str] = None, remote_name: str = 'origin', branch: str = 'main'):
        """
        Initialize Git publisher.
        
        Args:
            repo_path: Path to git repository (None = auto-detect from current dir)
            remote_name: Name of git remote (default: origin)
            branch: Branch to push to (default: main)
        """
        self.repo_path = repo_path or self._find_git_root()
        self.remote_name = remote_name
        self.branch = branch
    
    def _find_git_root(self) -> str:
        """Find the git repository root from current working directory."""
        try:
            result = subprocess.run(
                ['git', 'rev-parse', '--show-toplevel'],
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError:
            # If we're in the pipeline directory, use parent
            current = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            return current
    
    def _run_git(self, args: list, check: bool = True) -> Tuple[int, str, str]:
        """
        Run a git command.
        
        Args:
            args: List of git arguments
            check: Whether to raise exception on non-zero exit
            
        Returns:
            Tuple of (returncode, stdout, stderr)
        """
        cmd = ['git'] + args
        result = subprocess.run(
            cmd,
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )
        
        if check and result.returncode != 0:
            raise Exception(
                f"Git command failed: {' '.join(cmd)}\n"
                f"stderr: {result.stderr}"
            )
        
        return result.returncode, result.stdout, result.stderr
    
    def ensure_repo_initialized(self) -> bool:
        """Check if the directory is a git repository."""
        try:
            self._run_git(['rev-parse', '--git-dir'], check=True)
            return True
        except Exception:
            return False
    
    def init_repo(self) -> None:
        """Initialize a new git repository."""
        self._run_git(['init'], check=True)
        print(f"Initialized git repository at {self.repo_path}")
    
    def set_remote(self, remote_url: str) -> None:
        """
        Set or update the git remote.
        
        Args:
            remote_url: The HTTPS or SSH URL of the remote repository
        """
        # Check if remote exists
        returncode, stdout, _ = self._run_git(
            ['remote', 'get-url', self.remote_name], 
            check=False
        )
        
        if returncode == 0:
            # Remote exists, update it
            self._run_git(['remote', 'set-url', self.remote_name, remote_url])
            print(f"Updated remote {self.remote_name} to {remote_url}")
        else:
            # Add new remote
            self._run_git(['remote', 'add', self.remote_name, remote_url])
            print(f"Added remote {self.remote_name}: {remote_url}")
    
    def stage_files(self, file_paths: list) -> None:
        """
        Stage files for commit.
        
        Args:
            file_paths: List of file paths to stage (relative to repo root)
        """
        for path in file_paths:
            full_path = os.path.join(self.repo_path, path)
            if os.path.exists(full_path):
                self._run_git(['add', path])
                print(f"Staged: {path}")
            else:
                print(f"Warning: File not found: {path}")
    
    def stage_all(self) -> None:
        """Stage all changes."""
        self._run_git(['add', '.'])
        print("Staged all changes")
    
    def commit(self, message: str, allow_empty: bool = False) -> bool:
        """
        Create a commit.
        
        Args:
            message: Commit message
            allow_empty: Whether to allow empty commits
            
        Returns:
            True if commit was created, False if nothing to commit
        """
        # Check if there are changes to commit
        _, stdout, _ = self._run_git(['status', '--porcelain'], check=False)
        
        if not stdout.strip() and not allow_empty:
            print("No changes to commit")
            return False
        
        # Create commit
        args = ['commit', '-m', message]
        if allow_empty:
            args.append('--allow-empty')
        
        self._run_git(args)
        print(f"Created commit: {message[:50]}...")
        return True
    
    def push(self, force: bool = False) -> None:
        """
        Push commits to remote.
        
        Args:
            force: Whether to force push (use with caution!)
        """
        args = ['push', self.remote_name, self.branch]
        if force:
            args.append('--force')
        
        self._run_git(args)
        print(f"Pushed to {self.remote_name}/{self.branch}")
    
    def pull(self, rebase: bool = False) -> None:
        """Pull latest changes from remote."""
        args = ['pull', self.remote_name, self.branch]
        if rebase:
            args.append('--rebase')
        
        self._run_git(args)
        print(f"Pulled from {self.remote_name}/{self.branch}")
    
    def publish_report(self, report_path: str, summary: str = "") -> str:
        """
        Full pipeline: stage report and push to GitHub.
        
        Args:
            report_path: Path to the report file (relative to repo root)
            summary: Optional summary for commit message
            
        Returns:
            Commit hash
        """
        # Get relative path if full path provided
        if report_path.startswith(self.repo_path):
            rel_path = os.path.relpath(report_path, self.repo_path)
        else:
            rel_path = report_path
        
        # Stage the report
        self.stage_files([rel_path])
        
        # Create commit message
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        if summary:
            message = f"IoT Report: {timestamp} - {summary}"
        else:
            message = f"IoT Report: {timestamp}"
        
        # Commit
        committed = self.commit(message)
        
        if committed:
            # Push
            self.push()
            
            # Get commit hash
            _, stdout, _ = self._run_git(['rev-parse', '--short', 'HEAD'])
            commit_hash = stdout.strip()
            return commit_hash
        else:
            return "no-changes"


def main():
    """Test the git publisher."""
    publisher = GitPublisher()
    
    # Check if we're in a git repo
    if not publisher.ensure_repo_initialized():
        print("Not in a git repository. Run init_repo() first.")
        return
    
    print(f"Git repo root: {publisher.repo_path}")
    
    # Check git status
    _, stdout, _ = publisher._run_git(['status', '--short'], check=False)
    if stdout:
        print(f"\nUncommitted changes:\n{stdout}")
    else:
        print("\nNo uncommitted changes")


if __name__ == '__main__':
    main()
