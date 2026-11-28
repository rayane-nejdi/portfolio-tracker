import typing
import yfinance
import pandas

class Asset:
    def __init__(self, ticker: str, period: str):
        self.ticker = yfinance.Ticker(ticker)
        self.period = period

        self.informations: typing.Optional[dict] = None
        self.historic_data: typing.Optional[pandas.DataFrame] = None

    def fetch_informations(self) -> None:
        self.informations = self.ticker.info

    def fetch_historic_data(self) -> None:
        self.historic_data = self.ticker.history(period=self.period)

# ======= TESTING =======
if __name__ == '__main__':
    ticker = "AAPL"
    asset = Asset(ticker, "7d")
    asset.fetch_historic_data()
    print(asset.historic_data)