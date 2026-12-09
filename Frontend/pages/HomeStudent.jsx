import './HomeStudent.css'

const steps = [
  {
    number: '01',
    title: 'Tell us about you',
    text: 'Choose your university, accommodation budget, room preference and what matters most.',
    icon: <><path d="M7 3.8h10a2 2 0 0 1 2 2v14.4H5V5.8a2 2 0 0 1 2-2Z" /><path d="M9 3.8V2.5h6v1.3M8.5 9h7M8.5 12.5h7M8.5 16h4" /></>,
  },
  {
    number: '02',
    title: 'We compare neighbourhoods',
    text: 'Your priorities are measured against rent, transport, safety and everyday amenities.',
    icon: <><path d="M4 19.5h16M6.5 16V10m5 6V5.5m5 10.5v-8" /><path d="m5 7 6-3 5 2 3-2" /><circle cx="6.5" cy="9.5" r="1" /><circle cx="11.5" cy="4" r="1" /><circle cx="16.5" cy="7.5" r="1" /></>,
  },
  {
    number: '03',
    title: 'Explore your results',
    text: 'Compare ranked areas, match scores and the reasons each neighbourhood fits you.',
    icon: <><path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Z" /><circle cx="12" cy="10" r="2.3" /><path d="M19.5 3.5v3m-1.5-1.5h3" /></>,
  },
]

export default function HomeStudent() {
  return (
    <section className="hs-match" aria-labelledby="hs-match-title" data-site-tour="how-it-works">
      <img className="hs-botanical" src="/images/botanical/botanical-branch-1.png" alt="" aria-hidden="true" loading="lazy" />
      <div className="hs-section-intro">
        <p>HOW FIND MY DUBLIN WORKS</p>
        <h2 id="hs-match-title">Your preferences. Your neighbourhood. Your match.</h2>
      </div>
      <ol className="hs-steps">
        {steps.map((step, index) => (
          <li key={step.number} className={`hs-step hs-step-${index + 1}`}>
            <div className="hs-step-art">
              <span className="hs-step-number">{step.number}</span>
              <span className="hs-step-icon-wrap">
                <svg className="hs-step-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{step.icon}</svg>
              </span>
            </div>
            <div className="hs-step-copy">
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </div>
            {index < steps.length - 1 && (
              <span className="hs-step-connector" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M4 12h15m-6-6 6 6-6 6" /></svg>
              </span>
            )}
          </li>
        ))}
      </ol>
    </section>
  )
}
