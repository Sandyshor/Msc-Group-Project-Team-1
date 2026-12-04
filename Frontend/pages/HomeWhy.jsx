import { Link } from 'react-router-dom'
import './HomeWhy.css'

const cards = [
  {
    title: 'Explore Dublin districts',
    description: 'Discover Dublin districts and compare what each area offers.',
    href: '/districts',
    icon: <path d="M3.5 10.5 12 3.8l8.5 6.7M5.5 9.5v10h13v-10M9.5 19.5v-6h5v6" />,
  },
  {
    title: 'Explore universities',
    description: 'Discover the universities based in Dublin.',
    href: '/campuses',
    icon: <><path d="m2.5 8 9.5-4 9.5 4-9.5 4-9.5-4Z" /><path d="M6 9.5v5c3.8 2.8 8.2 2.8 12 0v-5M21.5 8v7" /><circle cx="21.5" cy="17" r="1" /></>,
  },
  {
    title: 'Explore places to visit in Dublin',
    description: 'Discover famous attractions and places to explore around the city.',
    href: '/attractions',
    icon: <><path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Z" /><circle cx="12" cy="10" r="2.3" /></>,
  },
]

function WhyCard({ title, description, href, icon }) {
  return (
    <Link className="hw-card" to={href}>
      <span className="hw-card-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{icon}</svg>
      </span>
      <span className="hw-card-title">{title}</span>
      <span className="hw-card-description">{description}</span>
      <span className="hw-card-arrow" aria-hidden="true">→</span>
    </Link>
  )
}

export default function HomeWhy() {
  return (
    <section className="hw-section" aria-labelledby="hw-title">
      <div className="hw-inner">
        <div className="hw-intro">
          <div className="hw-copy">
            <p className="hw-eyebrow">WHY DOES FIND MY DUBLIN EXIST?</p>
            <h2 id="hw-title">A more confident start to student life in Dublin.</h2>
            <p className="hw-description">
              Find My Dublin helps international students and students from Ireland who are new to the city. Explore districts that suit your budget and lifestyle, learn about Dublin, and use our matching tool to find neighbourhoods that fit your needs.
            </p>
          </div>
          <div className="hw-illustration">
            <img
              className="hw-skyline"
              src="/images/why-dublin-illustration.png"
              alt="Dublin skyline illustration with a Georgian building, clock tower and Samuel Beckett Bridge"
            />
          </div>
        </div>
        <div className="hw-cards">
          {cards.map((card) => <WhyCard key={card.href} {...card} />)}
        </div>
      </div>
    </section>
  )
}
