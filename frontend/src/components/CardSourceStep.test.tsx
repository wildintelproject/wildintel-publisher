import { describe, expect, it } from 'vitest'
import { isGitAddress } from './CardSourceStep'

describe('isGitAddress', () => {
  it('takes an address ending in .zip for a file to download, and the rest of web addresses for a repository', () => {
    expect(isGitAddress('https://example.org/releases/code-1.2.0.zip')).toBe(false)
    expect(isGitAddress('https://example.org/code.ZIP?download=1')).toBe(false) // the query is not part of the path
    expect(isGitAddress('https://github.com/user/repo')).toBe(true)
    expect(isGitAddress('https://github.com/user/repo.git')).toBe(true)
    expect(isGitAddress('  https://gitlab.com/group/sub/repo.git  ')).toBe(true)
  })

  it('takes ssh, git and scp-like addresses for a repository, and anything that is not an address for none', () => {
    expect(isGitAddress('git@github.com:user/repo.git')).toBe(true)
    expect(isGitAddress('ssh://git@example.org/user/repo.git')).toBe(true)
    expect(isGitAddress('git://example.org/user/repo.git')).toBe(true)
    expect(isGitAddress('/home/me/code')).toBe(false)
    expect(isGitAddress('C:\\code\\my-tool.zip')).toBe(false)
    expect(isGitAddress('')).toBe(false)
  })
})
