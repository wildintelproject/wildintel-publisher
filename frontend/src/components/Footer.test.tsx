import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Footer from './Footer'

const opensInAnotherTab = (link: HTMLElement) => {
  expect(link).toHaveAttribute('target', '_blank')
  expect(link).toHaveAttribute('rel', 'noopener noreferrer')
}

describe('Footer (#293)', () => {
  it('links to GitHub, Bluesky, Facebook and the website of the WildINTEL project, each in a new tab', () => {
    render(<Footer />)
    const links: [string, string][] = [
      ['WildINTEL project on GitHub', 'https://github.com/wildintelproject'],
      ['WildINTEL on Bluesky', 'https://bsky.app/profile/wildintel.bsky.social'],
      ['WildINTEL on Facebook', 'https://www.facebook.com/people/WildIntel/61556603674655/'],
      ['WildINTEL website', 'https://wildintel.eu/'],
    ]
    for (const [name, href] of links) {
      const link = screen.getByRole('link', { name, description: undefined })
      expect(link).toHaveAttribute('href', href)
      opensInAnotherTab(link)
    }
  })

  it('has the copyright as a link to the website of the project', () => {
    render(<Footer />)
    const copyright = screen.getByRole('link', { name: new RegExp(`© ${new Date().getFullYear()} WildINTEL project`) })
    expect(copyright).toHaveAttribute('href', 'https://wildintel.eu/')
    opensInAnotherTab(copyright)
  })
})
