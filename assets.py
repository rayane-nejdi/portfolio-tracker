import typing
import yfinance
import pandas

class Asset:
    def __init__(self, ticker: str, ):
        self.ticker = yfinance.Ticker(ticker)

        self._informations: typing.Optional[dict[str, typing.Any]] = self.ticker.info #type: ignore

    def get_price(self) -> float:
        return self._informations['previousClose'] # type: ignore

# ======= TESTING =======
if __name__ == '__main__':
    ticker = "BTC-EUR"
    asset = Asset(ticker)
    print(asset.get_price())