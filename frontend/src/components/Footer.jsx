import { Link } from 'react-router-dom';
import logo from '../assets/logo.png';

export default function Footer() {
    return (
        <footer className="bg-slate-900 text-gray-400 py-8 mt-auto relative z-10 font-medium border-t border-slate-800">
            <div className="max-w-6xl mx-auto px-4 flex flex-col items-center space-y-5">
                <nav className="flex items-center space-x-8 text-sm">
                    <Link to="/register" className="hover:text-white transition-colors">
                        Kayıt Formu
                    </Link>
                    <Link to="/login" className="hover:text-white transition-colors">
                        Giriş
                    </Link>
                </nav>

                <div>
                    <img
                        src={logo}
                        alt="LANGUAGE & EXAM CORE Logo"
                        className="w-16 h-16 object-contain mx-auto bg-white rounded-full p-1.5 shadow-lg"
                    />
                </div>

                <div className="text-center text-[13px] text-gray-400 max-w-3xl leading-relaxed">
                    <p className="text-slate-200 font-semibold tracking-wider">LANGUAGE &amp; EXAM CORE</p>
                    <p className="mt-1 font-light text-slate-400">
                        Bütünleşik Dil &amp; Sınav Merkezi &copy; {new Date().getFullYear()} Tüm hakları saklıdır.
                    </p>
                </div>
            </div>
        </footer>
    );
}
