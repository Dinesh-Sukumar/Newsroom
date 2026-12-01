import type { Metadata } from 'next';
import './styles.css';
export const metadata: Metadata={title:'Citydesk | Newsroom',description:'Bengaluru news operations dashboard'};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
