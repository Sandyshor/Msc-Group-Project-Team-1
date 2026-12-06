import './HomePage.css'
import HomeHero from './HomeHero'
import HomeFilm from './HomeFilm'
import HomeFaq from './HomeFaq'
import HomeStudent from './HomeStudent'
import HomeWhy from './HomeWhy'

function Home({ onStartTour, tourOpen }) {
  return (
    <div className="fd-home">
      <HomeHero onStartTour={onStartTour} tourOpen={tourOpen} />
      <HomeWhy />
      <HomeStudent />
      <HomeFilm />
      <HomeFaq />
    </div>
  )
}

export default Home
