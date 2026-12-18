"""Rebuild from existing local evidence only. No OCR runtime or downloads."""
import local146,compare146,context146,report146
if __name__=='__main__':
    local146.run()
    compare146.compare()
    context146.build()
    report146.build()
