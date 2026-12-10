import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import logo from '../assets/logo.png';

export default function Header() {
    const { isAuthenticated } = useAuth();

    return (
        <header className="sticky top-0 z-50 bg-slate-900 backdrop-blur-md text-white border-b border-white/10 shadow-[0_4px_20px_rgb(0,0,0,0.1)]">
            <div
                className={`max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-col md:flex-row items-center transition-all ${
                    isAuthenticated ? 'justify-center' : 'justify-between gap-4'
                }`}
            >
                {!isAuthenticated && (
                    <nav className="flex items-center space-x-6 text-sm md:text-base font-medium opacity-85 hover:opacity-100 transition-opacity">
                        <Link to="/register" className="hover:text-blue-400 transition-colors">
                            Kayıt Formu
                        </Link>
                    </nav>
                )}

                <div className="flex flex-col items-center group">
                    <div className="flex items-center justify-center space-x-4">
                        <img
                            src={logo}
                            alt="LANGUAGE & EXAM CORE Logo"
                            className="w-16 h-16 md:w-20 md:h-20 object-contain drop-shadow-md transform group-hover:scale-105 transition-transform duration-300 bg-white rounded-full p-1.5"
                        />
                        <div className="flex flex-col items-start">
                            <h1 className="text-xl md:text-2xl font-bold tracking-[0.12em] bg-clip-text text-transparent bg-gradient-to-r from-white to-slate-300">
                                LANGUAGE &amp; EXAM CORE
                            </h1>
                            <p className="text-xs text-sky-300/90 mt-1 tracking-[0.18em] font-light">
                                Bütünleşik Dil &amp; Sınav Merkezi
                            </p>
                        </div>
                    </div>
                </div>

                {!isAuthenticated && (
                    <nav className="flex items-center space-x-6 text-sm md:text-base font-medium opacity-85 hover:opacity-100 transition-opacity">
                        <Link to="/login" className="hover:text-blue-400 transition-colors">
                            Giriş
                        </Link>
                    </nav>
                )}
            </div>
            <div className="h-0.5 w-full bg-gradient-to-r from-blue-700 via-blue-500 to-blue-700 opacity-80"></div>
        </header>
    );
}
